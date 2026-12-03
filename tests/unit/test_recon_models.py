"""Unit tests for reconnaissance models."""

from datetime import UTC, datetime

from agentrx.recon.models import (
    ConsoleError,
    DiscoveredRoute,
    FailedRequest,
    FormInfo,
    InteractiveElement,
    PageInspectionResult,
    ReconReport,
    ReconSummary,
)

DURATION_SECONDS_TEST = 1.5
HTTP_NOT_FOUND = 404
HTTP_OK = 200


class TestInteractiveElement:
    """Test InteractiveElement model."""

    def test_create_minimal(self):
        elem = InteractiveElement(
            selector="#btn",
            tag="button",
            type="button",
        )
        assert elem.selector == "#btn"
        assert elem.tag == "button"
        assert elem.type == "button"
        assert elem.text is None
        assert elem.attributes == {}

    def test_create_full(self):
        elem = InteractiveElement(
            selector="a.nav-link",
            tag="a",
            type="link",
            text="Click me",
            attributes={"href": "/page", "class": "nav-link"},
        )
        assert elem.text == "Click me"
        assert elem.attributes["href"] == "/page"

    def test_serialization(self):
        elem = InteractiveElement(selector="#btn", tag="button", type="button")
        data = elem.model_dump()
        assert data["selector"] == "#btn"
        assert data["tag"] == "button"
        assert data["type"] == "button"


class TestFormInfo:
    """Test FormInfo model."""

    def test_create_form(self):
        form = FormInfo(
            selector="#form",
            action="/submit",
            method="POST",
            inputs=[],
        )
        assert form.action == "/submit"
        assert form.method == "POST"

    def test_default_method_get(self):
        form = FormInfo(selector="#form", inputs=[])
        assert form.method == "GET"


class TestDiscoveredRoute:
    """Test DiscoveredRoute model."""

    def test_create_route(self):
        route = DiscoveredRoute(
            url="https://example.com/page",
            title="Test Page",
            depth=1,
            parent_url="https://example.com/",
        )
        assert route.url == "https://example.com/page"
        assert route.depth == 1
        assert route.parent_url == "https://example.com/"
        assert route.elements == []
        assert route.forms == []

    def test_navigation_diagnostics_fields(self):
        """Test navigation diagnostics fields in DiscoveredRoute."""
        route = DiscoveredRoute(
            url="https://example.com/page",
            requested_url="https://example.com/page",
            final_url="https://example.com/page",
            response_received=True,
            http_status=HTTP_OK,
            wait_until="domcontentloaded",
            navigation_exception_type=None,
            navigation_exception_message=None,
        )
        assert route.requested_url == "https://example.com/page"
        assert route.final_url == "https://example.com/page"
        assert route.response_received is True
        assert route.http_status == HTTP_OK
        assert route.wait_until == "domcontentloaded"
        assert route.navigation_exception_type is None
        assert route.navigation_exception_message is None

    def test_navigation_diagnostics_timeout(self):
        """Test navigation diagnostics for timeout."""
        route = DiscoveredRoute(
            url="https://example.com/slow",
            requested_url="https://example.com/slow",
            final_url=None,
            response_received=False,
            http_status=None,
            wait_until="domcontentloaded",
            navigation_exception_type="PlaywrightTimeoutError",
            navigation_exception_message="Navigation timeout after 30000ms",
        )
        assert route.requested_url == "https://example.com/slow"
        assert route.final_url is None
        assert route.response_received is False
        assert route.http_status is None
        assert route.navigation_exception_type == "PlaywrightTimeoutError"
        assert "Navigation timeout" in route.navigation_exception_message


class TestReconSummary:
    """Test ReconSummary model."""

    def test_defaults(self):
        summary = ReconSummary()
        assert summary.total_routes == 0
        assert summary.total_elements == 0
        assert summary.total_forms == 0
        assert summary.total_inputs == 0
        assert summary.total_console_errors == 0
        assert summary.total_failed_requests == 0
        assert summary.max_depth_reached == 0


class TestReconReport:
    """Test ReconReport model."""

    def test_create_report(self):
        started = datetime.now(UTC)
        completed = datetime.now(UTC)

        report = ReconReport(
            base_url="https://example.com",
            started_at=started,
            completed_at=completed,
            duration_seconds=DURATION_SECONDS_TEST,
        )
        assert report.base_url == "https://example.com"
        assert report.duration_seconds == DURATION_SECONDS_TEST
        assert report.routes == []
        assert isinstance(report.summary, ReconSummary)


class TestConsoleError:
    """Test ConsoleError dataclass."""

    def test_create_error(self):
        error = ConsoleError(
            type="error",
            text="Test error message",
            location="https://example.com/script.js:10",
        )
        assert error.type == "error"
        assert error.text == "Test error message"
        assert error.location == "https://example.com/script.js:10"
        assert isinstance(error.timestamp, datetime)


class TestFailedRequest:
    """Test FailedRequest dataclass."""

    def test_create_failed_request(self):
        req = FailedRequest(
            url="https://example.com/api/data",
            method="GET",
            status=HTTP_NOT_FOUND,
            error="Not Found",
        )
        assert req.url == "https://example.com/api/data"
        assert req.method == "GET"
        assert req.status == HTTP_NOT_FOUND
        assert req.error == "Not Found"


class TestPageInspectionResult:
    """Test PageInspectionResult model."""

    def test_create_inspection(self):
        result = PageInspectionResult(
            url="https://example.com",
            title="Test Page",
        )
        assert result.url == "https://example.com"
        assert result.title == "Test Page"
        assert result.elements == []
        assert result.forms == []
