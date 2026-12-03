"""Custom exceptions for AgentRTX."""

from .browser import (
    BrowserError,
    BrowserLaunchError,
    ElementNotFoundError,
    NavigationError,
    PageLoadError,
    ScreenshotError,
)
from .config import ConfigError, InvalidConfigFileError, MissingConfigError, ValidationError
from .recon import (
    CrawlError,
    DuplicateRouteError,
    ExportError,
    InspectionError,
    MaxDepthExceededError,
    MaxRoutesExceededError,
    ReconError,
)

__all__ = [
    "BrowserError",
    "BrowserLaunchError",
    "NavigationError",
    "ScreenshotError",
    "PageLoadError",
    "ElementNotFoundError",
    "ReconError",
    "CrawlError",
    "InspectionError",
    "ExportError",
    "DuplicateRouteError",
    "MaxRoutesExceededError",
    "MaxDepthExceededError",
    "ConfigError",
    "ValidationError",
    "MissingConfigError",
    "InvalidConfigFileError",
]
