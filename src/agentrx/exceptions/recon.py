"""Reconnaissance-related exceptions."""


class ReconError(Exception):
    """Base exception for reconnaissance operations."""


class CrawlError(ReconError):
    """Raised when route crawling fails."""

    def __init__(self, url: str, message: str, depth: int | None = None):
        self.url = url
        self.depth = depth
        super().__init__(f"Crawl failed for {url} at depth {depth}: {message}")


class InspectionError(ReconError):
    """Raised when page inspection fails."""

    def __init__(self, url: str, message: str, selector: str | None = None):
        self.url = url
        self.selector = selector
        super().__init__(f"Inspection failed for {url}: {message}")


class ExportError(ReconError):
    """Raised when report export fails."""


class DuplicateRouteError(ReconError):
    """Raised when a duplicate route is detected (informational)."""


class MaxRoutesExceededError(ReconError):
    """Raised when maximum routes limit is reached."""


class MaxDepthExceededError(ReconError):
    """Raised when maximum crawl depth is reached."""
