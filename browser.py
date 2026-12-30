"""
browser.py
==========
Opens and closes the browser, and takes a screenshot when something fails.
Everything else is done from pages.py.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Page, Playwright, sync_playwright

from config import Settings


class BrowserSession:
    """
    One browser session stays open for the whole flow.
    It is opened once because every step runs against the same site, and
    opening a new browser for each task would only waste time with no benefit.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None

    def start(self) -> Page:
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(
            headless=self.settings.headless,
            slow_mo=self.settings.slow_mo_ms,
        )
        # accept_downloads=True is required so that we can receive the PDF file
        # downloaded by the "Generate PDF order" button.
        self.context = self._browser.new_context(
            accept_downloads=True,
            viewport={"width": 1440, "height": 900},
        )
        self.context.set_default_timeout(self.settings.action_timeout_ms)
        self.page = self.context.new_page()
        self.page.set_default_navigation_timeout(self.settings.action_timeout_ms * 2)
        return self.page

    def require_page(self) -> Page:
        if self.page is None:
            raise RuntimeError("The browser is not open, call start() first")
        return self.page

    def screenshot(self, label: str) -> Path | None:
        """Screenshot for a failure. If the browser itself has died, we skip it and carry on."""
        try:
            page = self.require_page()
            folder = self.settings.screenshot_dir
            folder.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            path = folder / f"{label}-{stamp}.png"
            page.screenshot(path=str(path), full_page=True)
            return path
        except Exception:
            return None

    def stop(self) -> None:
        """Close in reverse order, and swallow any error raised while closing."""
        for closer in (
            lambda: self.context.close() if self.context else None,
            lambda: self._browser.close() if self._browser else None,
            lambda: self._playwright.stop() if self._playwright else None,
        ):
            try:
                closer()
            except Exception:
                pass
        self.page = None
        self.context = None
        self._browser = None
        self._playwright = None
