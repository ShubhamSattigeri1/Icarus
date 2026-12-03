"""Browser-related exceptions."""


class BrowserError(Exception):
    """Base exception for browser operations."""


class BrowserLaunchError(BrowserError):
    """Raised when browser fails to launch."""


class NavigationError(BrowserError):
    """Raised when page navigation fails."""

    def __init__(self, url: str, message: str, original_error: Exception | None = None):
        self.url = url
        self.original_error = original_error
        super().__init__(f"Navigation failed for {url}: {message}")


class ScreenshotError(BrowserError):
    """Raised when screenshot capture fails."""


class PageLoadError(BrowserError):
    """Raised when page fails to load within timeout."""


class ElementNotFoundError(BrowserError):
    """Raised when expected element is not found."""
