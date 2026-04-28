"""
pipeline/runner.py
==================
Full ETL orchestration.

Usage (CLI):
  python -m pipeline.runner                    # run all active sources
  python -m pipeline.runner tradeline_supply   # run one source by slug
  python -m pipeline.runner --list             # list registered sources

Flow per source:
  1. Register source in source_registry
  2. Crawl → CrawlResult
  3. Extract → list[raw dicts]
  4. Deduplicate batch
  5. Normalize + tag each record
  6. Upsert to products table
  7. Log run result to scrape_run_log
"""
from __future__ import annotations

import asyncio
import logging
import sys
from dataclasses import dataclass
from typing import Type

import click
from rich.console import Console
from rich.table import Table

from config.settings import LOG_LEVEL, LOG_TO_FILE, LOG_DIR
from crawlers.base import BaseCrawler, CrawlResult
from db import SourceRegistry, Products, RunLog
from extractors.base import BaseExtractor
from transforms.deduplicator import dedup_batch
from transforms.normalizer import normalize_record
from transforms.tagger import apply_tags

# ── Logging setup ────────────────────────────────────────────────
LOG_DIR.mkdir(exist_ok=True)
handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
if LOG_TO_FILE:
    handlers.append(logging.FileHandler(LOG_DIR / "pipeline.log"))

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=handlers,
)
log = logging.getLogger("pipeline")
console = Console()


# ─────────────────────────────────────────────────────────────────
# SOURCE REGISTRY
# Define every source here. Add new sources to this dict.
# ─────────────────────────────────────────────────────────────────

@dataclass
class SourceDefinition:
    """Wires together a crawler, extractor, and source metadata."""
    crawler_cls:   Type[BaseCrawler]
    extractor_cls: Type[BaseExtractor]
    # Source registry fields
    source_name:   str
    source_url:    str
    source_type:   str
    category_focus: str
    lane_focus:    str
    quality_score: int
    # Source-level product defaults passed to normalizer
    source_meta:   dict


def _build_registry() -> dict[str, SourceDefinition]:
    """Import lazily to avoid circular imports and missing deps."""
    from crawlers.dynamic.tradeline_supply import TradelineSupplyCrawler
    from extractors.au_tradelines.tradeline_supply_extractor import (
        TradelineSupplyExtractor,
    )

    return {
        "tradeline_supply": SourceDefinition(
            crawler_cls   = TradelineSupplyCrawler,
            extractor_cls = TradelineSupplyExtractor,
            source_name   = "Tradeline Supply Company",
            source_url    = "https://www.tradelinesupply.com/pricing/",
            source_type   = "pricing_page",
            category_focus= "authorized_user_tradelines",
            lane_focus    = "consumer",
            quality_score = 80,
            source_meta   = {
                "legal_name":          "Tradeline Supply Company, LLC",
                "dba_name":            "Tradeline Supply",
                "lane":                "consumer",
                "category":            "authorized_user_tradelines",
                "bureaus":             ["Experian", "Equifax", "TransUnion"],
                "reporting_method":    "indirect",
                "intermediary":        "Broker",
                "reporting_frequency": "monthly",
                "positive_only":       True,
                "historical_backfill": False,
                "confidence_score":    80,
                "source_url":          "https://www.tradelinesupply.com/pricing/",
            },
        ),
        # ── Add new sources here ──────────────────────────────────
        # "rent_reporters": SourceDefinition(
        #     crawler_cls   = RentReportersCrawler,
        #     extractor_cls = RentReportersExtractor,
        #     ...
        # ),
    }


SOURCE_REGISTRY: dict[str, SourceDefinition] | None = None


def get_registry() -> dict[str, SourceDefinition]:
    global SOURCE_REGISTRY
    if SOURCE_REGISTRY is None:
        SOURCE_REGISTRY = _build_registry()
    return SOURCE_REGISTRY


# ─────────────────────────────────────────────────────────────────
# CORE ETL
# ─────────────────────────────────────────────────────────────────

async def run_source(slug: str) -> dict:
    """
    Run the full ETL pipeline for one source.
    Returns a stats dict.
    """
    registry = get_registry()
    if slug not in registry:
        raise ValueError(f"Unknown source slug: '{slug}'. "
                         f"Available: {list(registry.keys())}")

    defn = registry[slug]
    log.info("═══ Starting pipeline: %s ═══", slug)

    # 1. Register source
    source_id = SourceRegistry.upsert(
        source_name   = defn.source_name,
        source_url    = defn.source_url,
        source_type   = defn.source_type,
        category_focus= defn.category_focus,
        lane_focus    = defn.lane_focus,
        quality_score = defn.quality_score,
        scrape_config = {"renderer": "playwright"},
    )
    log.info("source_id = %d", source_id)

    # 2. Start run log
    run_id = RunLog.start(source_id, {"slug": slug})

    stats = {"found": 0, "inserted": 0, "updated": 0, "unchanged": 0, "errors": 0}

    try:
        # 3. Crawl
        crawler = defn.crawler_cls()
        crawl_result: CrawlResult = await crawler.run()

        if not crawl_result.success:
            raise RuntimeError(f"Crawl failed: {crawl_result.error}")

        # 4. Extract
        extractor = defn.extractor_cls()
        raw_records = extractor.safe_extract(crawl_result)
        stats["found"] = len(raw_records)

        # 5. Deduplicate batch
        raw_records = dedup_batch(raw_records)

        # 6. Normalize + tag + upsert each record
        for raw in raw_records:
            try:
                normalised = normalize_record(raw, defn.source_meta)
                normalised = apply_tags(normalised)

                outcome = Products.upsert(
                    source_id = source_id,
                    **normalised,
                )
                stats[outcome] += 1
                log.info("[%s] %s", outcome.upper(), normalised["product_name"])

            except Exception as exc:
                stats["errors"] += 1
                log.error("Upsert error for '%s': %s", raw.get("product_name"), exc)

        run_status = "success" if stats["errors"] == 0 else "partial"

    except Exception as exc:
        log.exception("Pipeline failed for %s: %s", slug, exc)
        run_status = "failed"
        RunLog.finish(run_id, status=run_status, error_message=str(exc), **stats)
        return stats

    # 7. Finish run log
    RunLog.finish(run_id, status=run_status, **stats)

    log.info(
        "═══ Done: %s | inserted=%d updated=%d unchanged=%d errors=%d ═══",
        slug, stats["inserted"], stats["updated"], stats["unchanged"], stats["errors"],
    )
    return stats


async def run_all() -> dict[str, dict]:
    """Run all registered sources sequentially."""
    results = {}
    for slug in get_registry():
        results[slug] = await run_source(slug)
    return results


# ─────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────

@click.command()
@click.argument("source_slug", required=False, default=None)
@click.option("--list", "list_sources", is_flag=True,
              help="List all registered source slugs.")
@click.option("--all", "run_all_flag", is_flag=True,
              help="Run all registered sources.")
def main(source_slug: str | None, list_sources: bool, run_all_flag: bool):
    """
    Data-Furnishing-ETL pipeline runner.

    \b
    Examples:
      python -m pipeline.runner tradeline_supply
      python -m pipeline.runner --all
      python -m pipeline.runner --list
    """
    registry = get_registry()

    if list_sources:
        table = Table(title="Registered Sources")
        table.add_column("Slug", style="cyan")
        table.add_column("Name")
        table.add_column("URL")
        for slug, defn in registry.items():
            table.add_row(slug, defn.source_name, defn.source_url)
        console.print(table)
        return

    if run_all_flag:
        asyncio.run(run_all())
    elif source_slug:
        asyncio.run(run_source(source_slug))
    else:
        click.echo("Specify a source slug, --all, or --list. Use --help for details.")


if __name__ == "__main__":
    main()