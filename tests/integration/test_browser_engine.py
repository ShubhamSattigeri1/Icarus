"""Integration tests for browser engine."""

import pytest

from agentrx.browser.engine import BrowserEngine
from agentrx.browser.navigator import Navigator
from agentrx.config import AgentRXSettings


class TestBrowserEngine:
    """Integration tests for BrowserEngine."""

    @pytest.fixture
    def settings(self):
        return AgentRXSettings(
            browser_headless=True,
            browser_viewport_width=800,
            browser_viewport_height=600,
            browser_timeout_ms=10000,
        )

    @pytest.mark.asyncio
    async def test_browser_launch_and_close(self, settings):
        """Test browser can launch and close."""
        engine = BrowserEngine(
            headless=settings.browser_headless,
            viewport_width=settings.browser_viewport_width,
            viewport_height=settings.browser_viewport_height,
            timeout_ms=settings.browser_timeout_ms,
        )

        await engine.launch()
        assert engine.is_running
        assert engine.browser is not None

        await engine.close()
        assert not engine.is_running

    @pytest.mark.asyncio
    async def test_context_manager(self, settings):
        """Test browser engine as async context manager."""
        async with BrowserEngine(
            headless=settings.browser_headless,
            viewport_width=settings.browser_viewport_width,
            viewport_height=settings.browser_viewport_height,
            timeout_ms=settings.browser_timeout_ms,
        ) as engine:
            assert engine.is_running

            context = await engine.new_context()
            assert context is not None

            page = await context.new_page()
            assert page is not None

            await context.close()

        assert not engine.is_running

    @pytest.mark.asyncio
    async def test_new_context_creation(self, settings):
        """Test creating new browser contexts."""
        async with BrowserEngine(
            headless=settings.browser_headless,
            viewport_width=settings.browser_viewport_width,
            viewport_height=settings.browser_viewport_height,
            timeout_ms=settings.browser_timeout_ms,
        ) as engine:
            context = await engine.new_context()
            assert context is not None

            await context.close()


class TestNavigator:
    """Integration tests for Navigator."""

    def test_validate_url_valid(self):
        """Test validating a valid URL."""
        nav = Navigator(allowed_domains=["example.com"])
        result = nav.validate_url("https://example.com/page")

        assert result.is_valid is True
        assert result.normalized_url == "https://example.com/page"

    def test_validate_url_invalid_domain(self):
        """Test rejecting URL from non-allowed domain."""
        nav = Navigator(allowed_domains=["example.com"])
        result = nav.validate_url("https://other.com/page")

        assert result.is_valid is False
        assert "not in allowed list" in result.error

    def test_validate_url_empty_allowed_allows_all(self):
        """Test that empty allowed_domains allows all domains."""
        nav = Navigator(allowed_domains=[])
        result = nav.validate_url("https://any-domain.com/page")

        assert result.is_valid is True

    def test_normalize_url(self):
        """Test URL normalization."""
        nav = Navigator()
        normalized = nav.normalize_url("https://EXAMPLE.COM/Path#fragment")

        assert normalized == "https://example.com/Path"

    def test_is_allowed_domain(self):
        """Test domain allowance checking."""
        nav = Navigator(allowed_domains=["example.com"])

        assert nav.is_allowed_domain("https://example.com/page") is True
        assert nav.is_allowed_domain("https://sub.example.com/page") is True
        assert nav.is_allowed_domain("https://other.com/page") is False

    def test_join_url(self):
        """Test URL joining."""
        nav = Navigator()

        result = nav.join_url("https://example.com/base", "page.html")
        assert result == "https://example.com/page.html"

        result = nav.join_url("https://example.com/base", "/absolute.html")
        assert result == "https://example.com/absolute.html"

        result = nav.join_url("https://example.com/base", "https://other.com/page")
        assert result == "https://other.com/page"
