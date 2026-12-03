"""Unit tests for configuration."""

import pytest

from agentrx.config import (
    DEFAULT_BROWSER_TIMEOUT_MS,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_ROUTES,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_VIEWPORT_HEIGHT,
    DEFAULT_VIEWPORT_WIDTH,
    AgentRXSettings,
    get_settings,
    reset_settings,
)

MAX_ROUTES_100 = 100


class TestConfig:
    """Test configuration management."""

    def setup_method(self):
        reset_settings()

    def teardown_method(self):
        reset_settings()

    def test_default_settings(self):
        """Test default settings values."""
        settings = AgentRXSettings()

        assert settings.browser_headless is True
        assert settings.browser_viewport_width == DEFAULT_VIEWPORT_WIDTH
        assert settings.browser_viewport_height == DEFAULT_VIEWPORT_HEIGHT
        assert settings.browser_timeout_ms == DEFAULT_BROWSER_TIMEOUT_MS
        assert settings.max_routes == DEFAULT_MAX_ROUTES
        assert settings.max_depth == DEFAULT_MAX_DEPTH
        assert settings.allowed_domains == []
        assert settings.output_dir == DEFAULT_OUTPUT_DIR
        assert settings.save_screenshots is True
        assert settings.screenshot_format == "png"
        assert "sqlite" in settings.database_url
        assert settings.log_level == "INFO"

    def test_env_override(self, monkeypatch):
        """Test environment variable overrides."""
        monkeypatch.setenv("AGENTRX_BROWSER_HEADLESS", "false")
        monkeypatch.setenv("AGENTRX_MAX_ROUTES", "100")
        monkeypatch.setenv("AGENTRX_ALLOWED_DOMAINS", '["example.com","test.com"]')

        reset_settings()
        settings = AgentRXSettings()

        assert settings.browser_headless is False
        assert settings.max_routes == MAX_ROUTES_100
        assert settings.allowed_domains == ["example.com", "test.com"]

    def test_settings_singleton(self):
        """Test settings singleton behavior."""
        settings1 = get_settings()
        settings2 = get_settings()

        assert settings1 is settings2

    def test_viewport_validation(self):
        """Test viewport dimension validation."""
        with pytest.raises(ValueError):
            AgentRXSettings(browser_viewport_width=100)  # Too small

        with pytest.raises(ValueError):
            AgentRXSettings(browser_viewport_width=5000)  # Too large

        with pytest.raises(ValueError):
            AgentRXSettings(browser_viewport_height=100)  # Too small

    def test_max_routes_validation(self):
        """Test max routes validation."""
        with pytest.raises(ValueError):
            AgentRXSettings(max_routes=0)

        with pytest.raises(ValueError):
            AgentRXSettings(max_routes=1001)

    def test_max_depth_validation(self):
        """Test max depth validation."""
        with pytest.raises(ValueError):
            AgentRXSettings(max_depth=-1)

        with pytest.raises(ValueError):
            AgentRXSettings(max_depth=11)
