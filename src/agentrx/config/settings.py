"""Settings management for AgentRTX using Pydantic Settings."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .constants import (
    DEFAULT_BROWSER_TIMEOUT_MS,
    DEFAULT_DATABASE_URL,
    DEFAULT_LOG_LEVEL,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_ROUTES,
    DEFAULT_NAVIGATION_WAIT_UNTIL,
    DEFAULT_OUTPUT_DIR,
    DEFAULT_SCREENSHOT_FORMAT,
    DEFAULT_STALE_SESSION_TIMEOUT_MINUTES,
    DEFAULT_VIEWPORT_HEIGHT,
    DEFAULT_VIEWPORT_WIDTH,
)


class AgentRXSettings(BaseSettings):
    """AgentRTX configuration settings loaded from environment variables and .env file."""

    browser_headless: bool = True
    browser_viewport_width: Annotated[int, Field(ge=320, le=3840)] = DEFAULT_VIEWPORT_WIDTH
    browser_viewport_height: Annotated[int, Field(ge=240, le=2160)] = DEFAULT_VIEWPORT_HEIGHT
    browser_timeout_ms: Annotated[int, Field(ge=1000)] = DEFAULT_BROWSER_TIMEOUT_MS
    navigation_wait_until: Literal["load", "domcontentloaded", "networkidle", "commit"] = (
        DEFAULT_NAVIGATION_WAIT_UNTIL
    )

    max_routes: Annotated[int, Field(ge=1, le=1000)] = DEFAULT_MAX_ROUTES
    max_depth: Annotated[int, Field(ge=0, le=10)] = DEFAULT_MAX_DEPTH
    allowed_domains: list[str] = []

    output_dir: Path = DEFAULT_OUTPUT_DIR
    save_screenshots: bool = True
    screenshot_format: str = DEFAULT_SCREENSHOT_FORMAT

    database_url: str = DEFAULT_DATABASE_URL

    log_level: str = DEFAULT_LOG_LEVEL
    log_file: Path | None = None

    stale_session_timeout_minutes: Annotated[int, Field(ge=1)] = (
        DEFAULT_STALE_SESSION_TIMEOUT_MINUTES
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="AGENTRX_",
        case_sensitive=False,
        extra="ignore",
    )


_settings: AgentRXSettings | None = None


def get_settings() -> AgentRXSettings:
    """Get the global settings instance (singleton)."""
    global _settings  # noqa: PLW0603
    if _settings is None:
        _settings = AgentRXSettings()
    return _settings


def reset_settings() -> None:
    """Reset the global settings instance (for testing)."""
    global _settings  # noqa: PLW0603
    _settings = None
