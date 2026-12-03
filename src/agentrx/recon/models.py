"""Pydantic models for reconnaissance data."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class RouteStatus(StrEnum):
    """Status of a discovered route."""

    SUCCESS = "success"
    TIMEOUT = "timeout"
    FAILED = "failed"
    SKIPPED = "skipped"
    AUTH_REQUIRED = "auth_required"


@dataclass
class ConsoleError:
    """Browser console error."""

    type: str
    text: str
    location: str | None = None
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: str | None = None
    url: str | None = None
    line_number: int | None = None
    column_number: int | None = None


@dataclass
class FailedRequest:
    """Failed network request."""

    url: str
    method: str
    status: int | None = None
    error: str = ""
    error_type: str = "unknown"  # "transport", "http_error", "unknown"
    timestamp: datetime = field(default_factory=datetime.now)
    correlation_id: str | None = None
    resource_type: str | None = None
    response_headers: dict[str, str] | None = None


class InteractiveElement(BaseModel):
    """Interactive element on a page."""

    model_config = ConfigDict(extra="allow")

    selector: str
    tag: str
    type: str
    text: str | None = None
    attributes: dict[str, str] = Field(default_factory=dict)


class InputInfo(BaseModel):
    """Form input information."""

    model_config = ConfigDict(extra="allow")

    selector: str
    name: str | None = None
    type: str
    required: bool = False
    placeholder: str | None = None
    value: str | None = None


class FormInfo(BaseModel):
    """Form information."""

    model_config = ConfigDict(extra="allow")

    selector: str
    action: str | None = None
    method: str = "GET"
    inputs: list[InputInfo] = Field(default_factory=list)


class HeadingInfo(BaseModel):
    """Heading information."""

    model_config = ConfigDict(extra="allow")

    level: int
    text: str
    selector: str


class DiscoveredRoute(BaseModel):
    """A discovered route with all its data."""

    model_config = ConfigDict(extra="allow")

    url: str
    title: str | None = None
    depth: int = 0
    parent_url: str | None = None
    elements: list[InteractiveElement] = Field(default_factory=list)
    forms: list[FormInfo] = Field(default_factory=list)
    headings: list[HeadingInfo] = Field(default_factory=list)
    console_errors: list[ConsoleError] = Field(default_factory=list)
    failed_requests: list[FailedRequest] = Field(default_factory=list)
    screenshot: str | None = None
    timestamp: datetime = Field(default_factory=datetime.now)
    navigation_duration_ms: float = 0.0
    inspection_duration_ms: float = 0.0
    screenshot_duration_ms: float = 0.0
    total_duration_ms: float = 0.0
    status: RouteStatus = RouteStatus.SUCCESS
    error_type: str | None = None
    error_message: str | None = None

    # Navigation diagnostics
    requested_url: str | None = None
    final_url: str | None = None
    response_received: bool = False
    http_status: int | None = None
    wait_until: str | None = None
    navigation_exception_type: str | None = None
    navigation_exception_message: str | None = None


class ReconSummary(BaseModel):
    """Summary statistics for a reconnaissance report."""

    model_config = ConfigDict(extra="allow")

    total_routes: int = 0
    total_elements: int = 0
    total_forms: int = 0
    total_inputs: int = 0
    total_console_errors: int = 0
    total_failed_requests: int = 0
    total_correlated_incidents: int = 0
    max_depth_reached: int = 0
    successful_routes: int = 0
    timeout_routes: int = 0
    failed_routes: int = 0
    skipped_routes: int = 0
    auth_required_routes: int = 0


class ReconReport(BaseModel):
    """Complete reconnaissance report."""

    model_config = ConfigDict(extra="allow")

    base_url: str
    started_at: datetime
    completed_at: datetime
    duration_seconds: float
    routes: list[DiscoveredRoute] = Field(default_factory=list)
    summary: ReconSummary = Field(default_factory=ReconSummary)


class PageInspectionResult(BaseModel):
    """Result of page inspection."""

    model_config = ConfigDict(extra="allow")

    url: str
    title: str | None = None
    elements: list[InteractiveElement] = Field(default_factory=list)
    forms: list[FormInfo] = Field(default_factory=list)
    headings: list[HeadingInfo] = Field(default_factory=list)
    console_errors: list[ConsoleError] = Field(default_factory=list)
    failed_requests: list[FailedRequest] = Field(default_factory=list)
    screenshot: str | None = None
    timestamp: datetime = Field(default_factory=datetime.now)
