"""
crawlers/dynamic/base_dynamic.py
=================================
Playwright-based base crawler for JS-heavy sites.
Subclass this instead of BaseCrawler when the target
page needs a real browser to render content.
"""
from __future__ import annotations

import asyncio
import logging

from playwright.async_api import (
    async_playwright,
    Browser,
    BrowserContext,
    Page,
    TimeoutError as PWTimeout,
)

from config.settings import HEADLESS, SCRAPE_DELAY_MS, REQUEST_TIMEOUT_MS
from crawlers.base import BaseCrawler, CrawlResult

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class PlaywrightCrawler(BaseCrawler):
    """
    Base for Playwright scrapers.

    Subclasses implement:
      - extract_page(page: Page) -> dict   ← receives the loaded page
    """

    WAIT_SELECTOR: str | None = None   # CSS selector to wait for before extracting
    VIEWPORT = {"width": 1440, "height": 900}

    def __init__(self):
        super().__init__()
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def _setup(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=HEADLESS)
        self._context = await self._browser.new_context(
            user_agent=USER_AGENT,
            viewport=self.VIEWPORT,
        )

    async def _get_page(self) -> Page:
        page = await self._context.new_page()
        page.set_default_timeout(REQUEST_TIMEOUT_MS)
        return page

    async def _navigate(self, page: Page, url: str) -> bool:
        """Navigate to URL. Returns True on success."""
        try:
            await page.goto(url, wait_until="domcontentloaded",
                            timeout=REQUEST_TIMEOUT_MS)
        except PWTimeout:
            self.log.error("Navigation timed out: %s", url)
            return False

        if self.WAIT_SELECTOR:
            try:
                await page.wait_for_selector(self.WAIT_SELECTOR, timeout=8_000)
            except PWTimeout:
                self.log.warning(
                    "Wait selector '%s' not found — proceeding anyway.",
                    self.WAIT_SELECTOR,
                )

        # Scroll to trigger lazy-loading
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await asyncio.sleep(SCRAPE_DELAY_MS / 1000)

        return True

    async def extract_page(self, page: Page) -> dict:
        """
        Override in subclass to extract data from the loaded page.
        Should return a dict of raw scraped data.
        """
        raise NotImplementedError

    async def fetch(self) -> CrawlResult:
        await self._setup()
        page = await self._get_page()
        ok = await self._navigate(page, self.SOURCE_URL)

        if not ok:
            return CrawlResult(
                source_slug=self.SOURCE_SLUG,
                source_url=self.SOURCE_URL,
                success=False,
                error="Navigation failed",
            )

        raw = await self.extract_page(page)
        return CrawlResult(
            source_slug=self.SOURCE_SLUG,
            source_url=self.SOURCE_URL,
            success=True,
            raw=raw,
        )

    async def close(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()