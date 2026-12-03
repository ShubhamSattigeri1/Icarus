"""Constants and default values for AgentRTX."""

from pathlib import Path
from typing import Literal

DEFAULT_VIEWPORT_WIDTH: int = 1280
DEFAULT_VIEWPORT_HEIGHT: int = 720
DEFAULT_MAX_ROUTES: int = 50
DEFAULT_MAX_DEPTH: int = 3
DEFAULT_BROWSER_TIMEOUT_MS: int = 30000
DEFAULT_OUTPUT_DIR: Path = Path("./agentrx-output")
DEFAULT_DATABASE_URL: str = "sqlite:///./agentrx.db"
DEFAULT_LOG_LEVEL: str = "INFO"
SUPPORTED_SCREENSHOT_FORMATS: tuple[str, ...] = ("png", "jpeg", "webp")
DEFAULT_SCREENSHOT_FORMAT: str = "png"
PROJECT_URL: str = "https://github.com/ShubhamSattigeri1/Icarus"
DEFAULT_USER_AGENT: str = f"AgentRTX/1.0.0 (+{PROJECT_URL})"
DEFAULT_STALE_SESSION_TIMEOUT_MINUTES: int = 30
DEFAULT_NAVIGATION_WAIT_UNTIL: Literal["load", "domcontentloaded", "networkidle", "commit"] = (
    "domcontentloaded"
)
