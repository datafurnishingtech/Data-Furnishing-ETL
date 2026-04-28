"""
crawlers/base.py
================
Abstract base every crawler must implement.

Lifecycle:
  1. pipeline calls  crawler.run()
  2. run() calls     crawler.fetch()   → raw data dict
  3. run() calls     crawler.close()
  4. pipeline passes raw data to the matching Extractor
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


log = logging.getLogger(__name__)


@dataclass
class CrawlResult:
    """Container for raw page data returned by a crawler."""
    source_slug: str          # e.g. 'tradeline_supply'
    source_url:  str
    success:     bool
    raw:         dict[str, Any] = field(default_factory=dict)
    error:       str | None = None


class BaseCrawler(ABC):
    """
    Every scraper inherits this.

    Subclasses must implement:
      - SOURCE_SLUG (class var)   — unique snake_case id, e.g. 'tradeline_supply'
      - SOURCE_URL  (class var)   — canonical URL to scrape
      - fetch()                  — async or sync, returns CrawlResult
    """

    SOURCE_SLUG: str = ""   # override in subclass
    SOURCE_URL:  str = ""   # override in subclass

    def __init__(self):
        self.log = logging.getLogger(f"crawler.{self.SOURCE_SLUG}")

    @abstractmethod
    async def fetch(self) -> CrawlResult:
        """
        Fetch the target page(s) and return a CrawlResult with
        raw HTML/JSON in result.raw.
        """
        ...

    async def run(self) -> CrawlResult:
        """
        Public entrypoint.  Wraps fetch() with error handling.
        Override only if you need pre/post hooks.
        """
        self.log.info("Starting crawl → %s", self.SOURCE_URL)
        try:
            result = await self.fetch()
        except Exception as exc:
            self.log.exception("Crawl failed: %s", exc)
            result = CrawlResult(
                source_slug=self.SOURCE_SLUG,
                source_url=self.SOURCE_URL,
                success=False,
                error=str(exc),
            )
        finally:
            await self.close()
        return result

    async def close(self) -> None:
        """Release any resources (browser, sessions). Override if needed."""
        pass