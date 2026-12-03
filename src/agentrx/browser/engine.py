"""Async Playwright browser engine management."""

import contextlib
from time import perf_counter
from typing import Any

from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright

from agentrx.config.constants import DEFAULT_USER_AGENT
from agentrx.exceptions import BrowserLaunchError
from agentrx.utils.profiling import get_profiler


class BrowserEngine:
    """Manages Playwright browser lifecycle."""

    def __init__(
        self,
        headless: bool = True,
        viewport_width: int = 1280,
        viewport_height: int = 720,
        timeout_ms: int = 30000,
        profiler: Any | None = None,
    ):
        self.headless = headless
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.timeout_ms = timeout_ms
        self._profiler = profiler or get_profiler()

        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    async def __aenter__(self) -> "BrowserEngine":
        await self.launch()
        return self

    async def __aexit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        await self.close()

    async def launch(self) -> None:
        """Launch the browser."""
        if self._browser:
            return

        launch_start = perf_counter()
        try:
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=self.headless,
                args=[
                    "--disable-blink-features=AutomationControlled",
                    "--disable-dev-shm-usage",
                    "--no-sandbox",
                ]
                if self.headless
                else [
                    "--disable-blink-features=AutomationControlled",
                ],
            )
        except Exception as e:
            raise BrowserLaunchError(f"Failed to launch browser: {e}") from e
        finally:
            self._profiler.record_browser_startup((perf_counter() - launch_start) * 1000)

    async def new_context(self, **kwargs: Any) -> BrowserContext:
        """Create a new browser context."""
        if not self._browser:
            await self.launch()

        assert self._browser is not None, "Browser not launched"
        context = await self._browser.new_context(
            viewport={"width": self.viewport_width, "height": self.viewport_height},
            user_agent=DEFAULT_USER_AGENT,
            **kwargs,
        )

        context.set_default_timeout(self.timeout_ms)
        context.set_default_navigation_timeout(self.timeout_ms)

        return context

    async def close(self) -> None:
        """Close the browser and cleanup."""
        if self._browser:
            with contextlib.suppress(Exception):
                await self._browser.close()
            self._browser = None

        if self._playwright:
            with contextlib.suppress(Exception):
                await self._playwright.stop()
            self._playwright = None

    @property
    def browser(self) -> Browser | None:
        return self._browser

    @property
    def is_running(self) -> bool:
        return self._browser is not None and self._browser.is_connected()
