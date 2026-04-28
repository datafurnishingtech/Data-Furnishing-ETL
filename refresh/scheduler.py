"""
refresh/scheduler.py
====================
Scheduled re-crawl daemon using APScheduler.

Run once and leave it running — it re-crawls each source
on its configured cron schedule and marks stale products.

Usage:
  python -m refresh.scheduler
"""
from __future__ import annotations

import asyncio
import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger

from config.settings import SCHEDULER_TIMEZONE, SOURCE_SCHEDULES, LOG_LEVEL, LOG_TO_FILE, LOG_DIR
from db.models import Products

LOG_DIR.mkdir(exist_ok=True)
handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
if LOG_TO_FILE:
    handlers.append(logging.FileHandler(LOG_DIR / "scheduler.log"))

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    handlers=handlers,
)
log = logging.getLogger("scheduler")


# ── Job functions ────────────────────────────────────────────────

def scrape_job(slug: str) -> None:
    """Synchronous wrapper around the async pipeline runner."""
    from pipeline.runner import run_source  # deferred import
    log.info("Scheduled run starting: %s", slug)
    try:
        asyncio.run(run_source(slug))
    except Exception as exc:
        log.exception("Scheduled run failed for %s: %s", slug, exc)


def freshness_maintenance_job() -> None:
    """
    Daily job to mark products as 'aging' or 'stale'
    based on how long since last verification.
    """
    aging_count = Products.mark_aging(days=7)
    stale_count = Products.mark_stale(days_without_verification=14)
    log.info(
        "Freshness update: %d marked aging, %d marked stale",
        aging_count, stale_count,
    )


# ── Scheduler setup ──────────────────────────────────────────────

def build_scheduler() -> BlockingScheduler:
    scheduler = BlockingScheduler(timezone=SCHEDULER_TIMEZONE)

    # Register a job for every source that has a schedule config
    for slug, cron_kwargs in SOURCE_SCHEDULES.items():
        trigger = CronTrigger(timezone=SCHEDULER_TIMEZONE, **cron_kwargs)
        scheduler.add_job(
            scrape_job,
            trigger=trigger,
            args=[slug],
            id=f"scrape_{slug}",
            name=f"Scrape: {slug}",
            misfire_grace_time=3600,  # 1 hour grace for missed jobs
            max_instances=1,
            replace_existing=True,
        )
        log.info("Scheduled '%s' with cron: %s", slug, cron_kwargs)

    # Daily freshness sweep at 04:00 UTC
    scheduler.add_job(
        freshness_maintenance_job,
        CronTrigger(hour=4, minute=0, timezone=SCHEDULER_TIMEZONE),
        id="freshness_maintenance",
        name="Freshness Maintenance",
        max_instances=1,
        replace_existing=True,
    )
    log.info("Scheduled freshness maintenance at 04:00 UTC daily.")

    return scheduler


def main() -> None:
    scheduler = build_scheduler()
    log.info("Scheduler starting. Press Ctrl+C to exit.")
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        log.info("Scheduler stopped.")


if __name__ == "__main__":
    main()