"""Browser diagnostics data models."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class ConsoleError:
    """Browser console error."""

    type: str
    text: str
    location: str | None = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type,
            "text": self.text,
            "location": self.location,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class FailedRequest:
    """Failed network request."""

    url: str
    method: str
    status: int | None = None
    error: str = ""
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "method": self.method,
            "status": self.status,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class PageMetrics:
    """Page performance metrics."""

    load_time_ms: float | None = None
    dom_content_loaded_ms: float | None = None
    resource_count: int = 0
    total_size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "load_time_ms": self.load_time_ms,
            "dom_content_loaded_ms": self.dom_content_loaded_ms,
            "resource_count": self.resource_count,
            "total_size_bytes": self.total_size_bytes,
        }
