"""
scrapers/au_tradelines/tradeline_supply.py
==========================================
Scraper for: https://www.tradelinesupply.com/pricing/
Category:    authorized_user_tradelines
Lane:        consumer
Bureaus:     Experian, Equifax, TransUnion
Method:      Indirect (Broker)

Incremental logic:
  - Registers source in source_registry (upsert on source_url)
  - Per product: hash raw_data → only INSERT/UPDATE if hash changed
  - Updates last_scraped_at on every run, regardless of changes
"""

import asyncio
import hashlib
import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

import psycopg2
import psycopg2.extras
from playwright.async_api import async_playwright, Page, TimeoutError as PWTimeout

# ─────────────────────────────────────────────
# CONFIG  (override via env / settings.py)
# ─────────────────────────────────────────────
DB_DSN = "postgresql://postgres:dost@localhost:5432/data_furnishing"

SOURCE_URL      = "https://www.tradelinesupply.com/pricing/"
SOURCE_NAME     = "Tradeline Supply Company"
CATEGORY_FOCUS  = "authorized_user_tradelines"
LANE_FOCUS      = "consumer"

KNOWN_BUREAUS        = ["Experian", "Equifax", "TransUnion"]
REPORTING_METHOD     = "indirect"
INTERMEDIARY         = "Broker"
REPORTING_FREQUENCY  = "monthly"
POSITIVE_ONLY        = True
HISTORICAL_BACKFILL  = False
CONFIDENCE_SCORE     = 80   # well-known vendor, structured pricing page

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
log = logging.getLogger("tradeline_supply")


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def stable_hash(obj: Any) -> str:
    """Deterministic SHA-256 of a JSON-serialisable object."""
    dumped = json.dumps(obj, sort_keys=True, default=str)
    return hashlib.sha256(dumped.encode()).hexdigest()


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def clean_price(raw: str) -> str:
    """Normalise a price string like '$149.00' → '$149.00' (strip junk)."""
    if not raw:
        return ""
    return re.sub(r"\s+", " ", raw.strip())


def parse_credit_limit(raw: str) -> str | None:
    """Extract credit limit from strings like '$5,000', '5000', '$5K'."""
    if not raw:
        return None
    raw = raw.replace(",", "").replace("$", "").strip()
    match = re.search(r"(\d+(?:\.\d+)?)\s*[kK]?", raw)
    if not match:
        return None
    val = float(match.group(1))
    if "k" in raw.lower():
        val *= 1000
    return f"${int(val):,}"


def parse_age(raw: str) -> str | None:
    """Extract age string like '2 years 3 months' from messy text."""
    if not raw:
        return None
    raw = raw.strip()
    # Normalize common patterns
    raw = re.sub(r"\s+", " ", raw)
    return raw if raw else None


# ─────────────────────────────────────────────
# DATABASE LAYER
# ─────────────────────────────────────────────

class DB:
    def __init__(self, dsn: str):
        self.conn = psycopg2.connect(dsn)
        self.conn.autocommit = False
        psycopg2.extras.register_default_jsonb(self.conn)

    def close(self):
        self.conn.close()

    # -- source_registry -------------------------------------------------

    def upsert_source(self) -> int:
        """
        Insert or update source_registry row for Tradeline Supply.
        Returns the source id.
        """
        sql = """
        INSERT INTO public.source_registry (
            source_name, source_url, source_type,
            category_focus, lane_focus,
            is_active, last_scraped_at,
            source_quality_score, scrape_config
        ) VALUES (
            %(name)s, %(url)s, 'pricing_page',
            %(cat)s, %(lane)s,
            TRUE, %(now)s,
            80,
            '{"renderer": "playwright", "wait_for": ".tradeline-listing, table, [class*=pricing]"}'::jsonb
        )
        ON CONFLICT (source_url) DO UPDATE SET
            last_scraped_at    = EXCLUDED.last_scraped_at,
            is_active          = TRUE,
            updated_at         = NOW()
        RETURNING id;
        """
        with self.conn.cursor() as cur:
            cur.execute(sql, {
                "name": SOURCE_NAME,
                "url":  SOURCE_URL,
                "cat":  CATEGORY_FOCUS,
                "lane": LANE_FOCUS,
                "now":  now_utc(),
            })
            row = cur.fetchone()
            self.conn.commit()
            return row[0]

    # -- products --------------------------------------------------------

    def get_existing_hash(self, source_id: int, product_name: str) -> str | None:
        """
        Return the stored SHA-256 of raw_data for this product, or None.
        Keyed by (source_id, product_name).
        """
        sql = """
        SELECT raw_data->>'_content_hash'
        FROM   public.products
        WHERE  source_id = %s AND product_name = %s
        LIMIT  1;
        """
        with self.conn.cursor() as cur:
            cur.execute(sql, (source_id, product_name))
            row = cur.fetchone()
            return row[0] if row else None

    def upsert_product(self, source_id: int, record: dict) -> str:
        """
        Upsert a product row.
        Returns 'inserted', 'updated', or 'unchanged'.
        """
        product_name = record["product_name"]
        new_hash     = stable_hash({k: v for k, v in record["raw_data"].items()
                                    if k != "_content_hash"})
        old_hash     = self.get_existing_hash(source_id, product_name)

        if old_hash == new_hash:
            # Touch last_verified_at even if no changes
            sql_touch = """
            UPDATE public.products
            SET    last_verified_at = NOW(),
                   freshness_status = 'fresh',
                   updated_at       = NOW()
            WHERE  source_id = %s AND product_name = %s;
            """
            with self.conn.cursor() as cur:
                cur.execute(sql_touch, (source_id, product_name))
            self.conn.commit()
            return "unchanged"

        record["raw_data"]["_content_hash"] = new_hash

        sql = """
        INSERT INTO public.products (
            source_id, legal_name, dba_name, product_name,
            lane, category, subcategory,
            bureaus, reporting_method, intermediary,
            reporting_frequency, positive_only, historical_backfill,
            pricing, eligibility_notes, approval_type,
            source_url, captured_at, last_verified_at,
            confidence_score, verified_by, freshness_status,
            notes, raw_data, is_approved
        ) VALUES (
            %(source_id)s, %(legal_name)s, %(dba_name)s, %(product_name)s,
            %(lane)s, %(category)s, %(subcategory)s,
            %(bureaus)s, %(reporting_method)s, %(intermediary)s,
            %(reporting_frequency)s, %(positive_only)s, %(historical_backfill)s,
            %(pricing)s, %(eligibility_notes)s, %(approval_type)s,
            %(source_url)s, %(captured_at)s, %(last_verified_at)s,
            %(confidence_score)s, %(verified_by)s, %(freshness_status)s,
            %(notes)s, %(raw_data)s, %(is_approved)s
        )
        ON CONFLICT (source_id, product_name)   -- requires unique index below *
        DO UPDATE SET
            pricing            = EXCLUDED.pricing,
            eligibility_notes  = EXCLUDED.eligibility_notes,
            bureaus            = EXCLUDED.bureaus,
            raw_data           = EXCLUDED.raw_data,
            last_verified_at   = EXCLUDED.last_verified_at,
            freshness_status   = 'fresh',
            confidence_score   = EXCLUDED.confidence_score,
            updated_at         = NOW();
        """
        # * Run once in DB:
        #   CREATE UNIQUE INDEX IF NOT EXISTS uq_products_source_name
        #   ON public.products(source_id, product_name);

        params = {
            "source_id":          source_id,
            "legal_name":         "Tradeline Supply Company, LLC",
            "dba_name":           "Tradeline Supply",
            "product_name":       product_name,
            "lane":               "consumer",
            "category":           "authorized_user_tradelines",
            "subcategory":        record.get("subcategory"),
            "bureaus":            KNOWN_BUREAUS,
            "reporting_method":   REPORTING_METHOD,
            "intermediary":       INTERMEDIARY,
            "reporting_frequency": REPORTING_FREQUENCY,
            "positive_only":      POSITIVE_ONLY,
            "historical_backfill": HISTORICAL_BACKFILL,
            "pricing":            record.get("pricing"),
            "eligibility_notes":  record.get("eligibility_notes"),
            "approval_type":      "open",
            "source_url":         SOURCE_URL,
            "captured_at":        now_utc(),
            "last_verified_at":   now_utc(),
            "confidence_score":   CONFIDENCE_SCORE,
            "verified_by":        "scraper",
            "freshness_status":   "fresh",
            "notes":              record.get("notes"),
            "raw_data":           psycopg2.extras.Json(record["raw_data"]),
            "is_approved":        False,
        }

        with self.conn.cursor() as cur:
            cur.execute(sql, params)
        self.conn.commit()
        return "inserted" if old_hash is None else "updated"


# ─────────────────────────────────────────────
# SCRAPING LAYER  (Playwright)
# ─────────────────────────────────────────────

async def wait_for_content(page: Page) -> None:
    """
    Wait for the pricing table / listing to become visible.
    Tradeline Supply renders server-side but has some JS widgets.
    """
    selectors = [
        "table",
        "[class*='tradeline']",
        "[class*='pricing']",
        "[class*='listing']",
        ".au-listing",
    ]
    for sel in selectors:
        try:
            await page.wait_for_selector(sel, timeout=8_000)
            log.info("Content found with selector: %s", sel)
            return
        except PWTimeout:
            continue
    log.warning("No known content selector matched — scraping whatever is loaded.")


async def extract_tradelines(page: Page) -> list[dict]:
    """
    Pull tradeline rows from the pricing page.

    The page renders an HTML table (or card grid) with columns like:
        Card Name | Credit Limit | Age | Price | Bureaus | ...

    We try three strategies in priority order:
      1. Structured <table> rows
      2. Repeating card/listing divs
      3. Raw text fallback (AI-assist flag set)
    """
    records: list[dict] = []

    # ── Strategy 1: HTML table ──────────────────────────────────────────
    table_data = await page.evaluate("""
    () => {
        const rows = [];
        const tables = document.querySelectorAll('table');
        for (const table of tables) {
            // Grab header
            const headerCells = Array.from(
                table.querySelectorAll('thead th, thead td, tr:first-child th, tr:first-child td')
            ).map(c => c.innerText.trim().toLowerCase());

            if (headerCells.length === 0) continue;

            const dataRows = table.querySelectorAll('tbody tr, tr');
            for (const row of dataRows) {
                const cells = Array.from(row.querySelectorAll('td, th'))
                              .map(c => c.innerText.trim());
                if (cells.length < 2) continue;
                // Build a loose key→value map
                const obj = { _source: 'table', _headers: headerCells, _cells: cells };
                headerCells.forEach((h, i) => { obj[h] = cells[i] || ''; });
                rows.push(obj);
            }
        }
        return rows;
    }
    """)

    if table_data and len(table_data) > 1:
        log.info("Strategy 1 (table): found %d raw rows", len(table_data))
        for row in table_data:
            rec = _normalize_table_row(row)
            if rec:
                records.append(rec)
        if records:
            return records

    # ── Strategy 2: Card / listing divs ────────────────────────────────
    card_data = await page.evaluate("""
    () => {
        const cards = [];
        // Common class patterns on AU tradeline sites
        const selectors = [
            '[class*="tradeline-item"]',
            '[class*="listing-item"]',
            '[class*="product-card"]',
            '[class*="au-card"]',
            '.package',
        ];
        for (const sel of selectors) {
            const els = document.querySelectorAll(sel);
            if (els.length > 0) {
                els.forEach(el => cards.push({
                    _source: 'card',
                    _selector: sel,
                    _text: el.innerText.trim(),
                    _html: el.innerHTML.substring(0, 2000),
                }));
                break;
            }
        }
        return cards;
    }
    """)

    if card_data:
        log.info("Strategy 2 (cards): found %d elements", len(card_data))
        for card in card_data:
            rec = _normalize_card(card)
            if rec:
                records.append(rec)
        if records:
            return records

    # ── Strategy 3: Raw page text fallback ─────────────────────────────
    log.warning("Strategies 1 & 2 yielded nothing — capturing raw page text.")
    raw_text = await page.evaluate("() => document.body.innerText")
    records.append({
        "product_name":      f"{SOURCE_NAME} – Pricing (raw capture)",
        "pricing":           None,
        "eligibility_notes": None,
        "subcategory":       None,
        "notes":             "Structured extraction failed; raw text captured for AI processing.",
        "raw_data": {
            "_source":   "raw_text_fallback",
            "page_text": raw_text[:8000],
            "scraped_at": str(now_utc()),
        },
    })
    return records


# ── Row normalizers ─────────────────────────────────────────────────────

def _header_value(row: dict, *keys: str) -> str:
    """
    Look up a value in a header-keyed dict using partial key matches.
    e.g. 'credit limit' matches key 'credit limit (usd)'.
    """
    for key in keys:
        for h, v in row.items():
            if key in str(h).lower():
                return str(v).strip()
    return ""


def _normalize_table_row(row: dict) -> dict | None:
    """Convert a raw table row dict → normalised product record."""
    # Skip header re-rows or empty rows
    cells = row.get("_cells", [])
    if not cells or all(c == "" for c in cells):
        return None
    if cells == row.get("_headers", []):
        return None

    card_name   = _header_value(row, "card", "name", "tradeline", "account")
    credit_lim  = _header_value(row, "credit limit", "limit", "cl")
    age         = _header_value(row, "age", "years", "history")
    price       = _header_value(row, "price", "cost", "fee", "amount")
    bureaus_raw = _header_value(row, "bureau", "reporting")
    notes_raw   = _header_value(row, "notes", "details", "info")

    # If no card name found, build one from first non-empty cell
    if not card_name:
        card_name = next((c for c in cells if c), None)
    if not card_name:
        return None

    # Build a clean product name
    parts = [card_name]
    if credit_lim:
        cl = parse_credit_limit(credit_lim)
        if cl:
            parts.append(cl)
    if age:
        parts.append(parse_age(age) or age)
    product_name = " | ".join(parts)

    # Pricing summary
    pricing_parts = []
    if price:
        pricing_parts.append(f"Price: {clean_price(price)}")
    if credit_lim:
        pricing_parts.append(f"CL: {credit_lim}")
    pricing_str = "; ".join(pricing_parts) if pricing_parts else None

    # Bureau detection from cell text
    detected_bureaus = _detect_bureaus(bureaus_raw or " ".join(cells))

    return {
        "product_name":      product_name,
        "pricing":           pricing_str,
        "eligibility_notes": notes_raw or None,
        "subcategory":       "au_tradelines",
        "notes":             None,
        "raw_data": {
            "_source":      "table",
            "card_name":    card_name,
            "credit_limit": credit_lim,
            "age":          age,
            "price":        price,
            "bureaus_raw":  bureaus_raw,
            "all_cells":    cells,
            "scraped_at":   str(now_utc()),
            "bureaus_detected": detected_bureaus,
        },
    }


def _normalize_card(card: dict) -> dict | None:
    """Extract product info from a card/div's inner text."""
    text = card.get("_text", "")
    if not text:
        return None

    lines = [l.strip() for l in text.splitlines() if l.strip()]

    # Heuristic: first meaningful line = card name
    card_name = lines[0] if lines else "Unknown Card"

    # Price pattern: $NNN or $NNN.NN
    price_match = re.search(r"\$\s*[\d,]+(?:\.\d{2})?", text)
    price       = price_match.group(0) if price_match else None

    # Credit limit
    cl_match = re.search(
        r"(?:credit\s+limit|cl)[:\s]+\$?([\d,]+(?:k)?)",
        text, re.IGNORECASE
    )
    credit_lim = cl_match.group(0) if cl_match else None

    # Age
    age_match = re.search(
        r"(\d+)\s*(?:year|yr)s?\s*(?:(\d+)\s*(?:month|mo)s?)?",
        text, re.IGNORECASE
    )
    age = age_match.group(0) if age_match else None

    product_name = card_name
    if credit_lim:
        product_name += f" | {credit_lim}"
    if age:
        product_name += f" | {age}"

    pricing_parts = []
    if price:
        pricing_parts.append(f"Price: {price}")
    if credit_lim:
        pricing_parts.append(f"CL: {credit_lim}")

    return {
        "product_name":      product_name,
        "pricing":           "; ".join(pricing_parts) or None,
        "eligibility_notes": None,
        "subcategory":       "au_tradelines",
        "notes":             None,
        "raw_data": {
            "_source":    "card",
            "card_name":  card_name,
            "price":      price,
            "age":        age,
            "credit_lim": credit_lim,
            "full_text":  text[:1000],
            "scraped_at": str(now_utc()),
            "bureaus_detected": _detect_bureaus(text),
        },
    }


def _detect_bureaus(text: str) -> list[str]:
    """Return which of the 3 bureaus are mentioned in the text."""
    text = text.lower()
    found = []
    if "experian" in text:
        found.append("Experian")
    if "equifax" in text:
        found.append("Equifax")
    if "transunion" in text or "trans union" in text:
        found.append("TransUnion")
    # If none mentioned explicitly, default to all 3 (TSC reports to all)
    return found if found else KNOWN_BUREAUS


# ─────────────────────────────────────────────
# ORCHESTRATION
# ─────────────────────────────────────────────

async def run_scraper():
    log.info("══════════════════════════════════════════")
    log.info(" Tradeline Supply Company — Pricing Scrape")
    log.info("══════════════════════════════════════════")

    # 1. DB connection + source registration
    db = DB(DB_DSN)
    source_id = db.upsert_source()
    log.info("source_registry id = %d", source_id)

    # 2. Playwright fetch
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        ctx     = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1440, "height": 900},
        )
        page = await ctx.new_page()

        log.info("Navigating → %s", SOURCE_URL)
        try:
            await page.goto(SOURCE_URL, wait_until="domcontentloaded", timeout=30_000)
        except PWTimeout:
            log.error("Page load timed out.")
            await browser.close()
            db.close()
            return

        await wait_for_content(page)

        # Extra scroll to trigger lazy-load
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(2)

        records = await extract_tradelines(page)
        await browser.close()

    log.info("Extracted %d product record(s)", len(records))

    # 3. Incremental upserts
    stats = {"inserted": 0, "updated": 0, "unchanged": 0, "errors": 0}
    for rec in records:
        try:
            outcome = db.upsert_product(source_id, rec)
            stats[outcome] += 1
            log.info("[%s] %s", outcome.upper(), rec["product_name"])
        except Exception as exc:
            stats["errors"] += 1
            log.error("Upsert failed for '%s': %s", rec.get("product_name"), exc)
            db.conn.rollback()

    db.close()

    log.info("──────────────────────────────────────────")
    log.info(
        "Done. inserted=%d  updated=%d  unchanged=%d  errors=%d",
        stats["inserted"], stats["updated"], stats["unchanged"], stats["errors"],
    )


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    asyncio.run(run_scraper())