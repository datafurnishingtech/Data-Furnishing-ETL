"""
crawlers/dynamic/tradeline_supply.py
=====================================
Crawler for: https://www.tradelinesupply.com/pricing/

Responsibility: navigate to the page, capture raw HTML + structured
DOM data.  No normalization here — that's the Extractor's job.
"""
from __future__ import annotations

from playwright.async_api import Page

from crawlers.dynamic.base_dynamic import PlaywrightCrawler


class TradelineSupplyCrawler(PlaywrightCrawler):

    SOURCE_SLUG   = "tradeline_supply"
    SOURCE_URL    = "https://www.tradelinesupply.com/pricing/"
    WAIT_SELECTOR = "table, [class*='tradeline'], [class*='listing'], [class*='pricing']"

    async def extract_page(self, page: Page) -> dict:
        """
        Capture multiple raw representations of the pricing page.
        Returns dict with keys: table_rows, card_elements, page_text, page_url.
        The Extractor decides which representation to use.
        """
        # ── Raw table rows ────────────────────────────────────────
        table_rows = await page.evaluate("""
        () => {
            const tables = document.querySelectorAll('table');
            const rows = [];
            for (const table of tables) {
                const headers = Array.from(
                    table.querySelectorAll('thead th, thead td')
                ).map(c => c.innerText.trim().toLowerCase());

                // Fallback: use first row as headers
                const allRows = table.querySelectorAll('tr');
                let hdrs = headers;
                if (hdrs.length === 0 && allRows.length > 0) {
                    hdrs = Array.from(allRows[0].querySelectorAll('th,td'))
                               .map(c => c.innerText.trim().toLowerCase());
                }

                const dataRows = table.querySelectorAll('tbody tr');
                const targets  = dataRows.length > 0 ? dataRows : Array.from(allRows).slice(1);

                for (const row of targets) {
                    const cells = Array.from(row.querySelectorAll('td,th'))
                                       .map(c => c.innerText.trim());
                    if (cells.length < 2 || cells.every(c => c === '')) continue;
                    const obj = { _headers: hdrs, _cells: cells };
                    hdrs.forEach((h, i) => { obj[h] = cells[i] ?? ''; });
                    rows.push(obj);
                }
            }
            return rows;
        }
        """)

        # ── Card / div elements ───────────────────────────────────
        card_elements = await page.evaluate("""
        () => {
            const selectors = [
                '[class*="tradeline-item"]', '[class*="listing-item"]',
                '[class*="product-card"]',   '[class*="au-card"]',
                '[class*="tradeline-row"]',  '.package', '.offer',
            ];
            for (const sel of selectors) {
                const els = document.querySelectorAll(sel);
                if (els.length > 0) {
                    return Array.from(els).map(el => ({
                        _selector: sel,
                        text: el.innerText.trim(),
                        html: el.innerHTML.substring(0, 3000),
                    }));
                }
            }
            return [];
        }
        """)

        # ── Raw page text (last resort) ───────────────────────────
        page_text = await page.evaluate("() => document.body.innerText")
        page_url  = page.url

        return {
            "table_rows":    table_rows,
            "card_elements": card_elements,
            "page_text":     page_text[:12000],
            "page_url":      page_url,
        }