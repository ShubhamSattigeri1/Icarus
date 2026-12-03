"""Browser engine module for AgentRTX."""

from .diagnostics import ConsoleError, FailedRequest
from .engine import BrowserEngine
from .navigator import Navigator
from .screenshots import capture_screenshot

__all__ = [
    "BrowserEngine",
    "Navigator",
    "capture_screenshot",
    "ConsoleError",
    "FailedRequest",
]
