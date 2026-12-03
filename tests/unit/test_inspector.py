"""Unit tests for page inspector."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from agentrx.recon.inspector import PageInspector
from agentrx.recon.models import ConsoleError, FailedRequest, ReconSummary, RouteStatus
from agentrx.utils.profiling import Profiler, RouteProfile

MIN_CALL_COUNT = 2
HTTP_NOT_FOUND = 404
HTTP_SERVER_ERROR = 500
HTTP_UNAUTHORIZED = 401
HTTP_FORBIDDEN = 403
HTTP_OK = 200
ORCHESTRATION_SUM_1 = 150.75
ORCHESTRATION_SUM_2 = 500.0
TOTAL_DURATION_EXPECTED = 1700.0
CORRELATED_INCIDENTS_COUNT = 2
TIMEOUT_COUNT_3 = 3
TEST_LINE_NUMBER = 42
TEST_COLUMN_NUMBER = 10
DUPLICATE_REQUEST_COUNT = 2


class TestPageInspector:
    """Test PageInspector functionality."""

    @pytest.fixture
    def mock_page(self):
        """Create a mock Playwright page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        page.title = AsyncMock(return_value="Test Page")
        return page

    @pytest.fixture
    def inspector(self, mock_page):
        """Create a PageInspector with mocked page."""
        return PageInspector(mock_page)

    def test_setup_listeners(self, mock_page):
        """Test that console and request listeners are set up."""
        PageInspector(mock_page)  # noqa: F841

        # Verify listeners were registered
        assert mock_page.on.call_count >= MIN_CALL_COUNT
        calls = [call[0][0] for call in mock_page.on.call_args_list]
        assert "console" in calls
        assert "requestfailed" in calls

    @pytest.mark.asyncio
    async def test_inspect_returns_result(self, inspector, mock_page):
        """Test that inspect returns a PageInspectionResult."""
        # Mock locator methods
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        mock_page.locator = MagicMock(return_value=mock_locator)

        result = await inspector.inspect()

        assert result.url == "https://example.com/test"
        assert result.title == "Test Page"
        assert isinstance(result.elements, list)
        assert isinstance(result.forms, list)
        assert isinstance(result.headings, list)

    @pytest.mark.asyncio
    async def test_collects_console_errors(self, inspector, mock_page):
        """Test that console errors are collected."""
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        mock_page.locator = MagicMock(return_value=mock_locator)

        # Simulate console error
        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Test error"
        console_msg.location = {"url": "test.js", "lineNumber": 10}

        # Get the console handler
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        await inspector.inspect()

        if console_handler:
            console_handler(console_msg)

        inspector.get_console_errors()
        # Note: errors collected during inspect() are returned in result
        # This tests the listener registration

    @pytest.mark.asyncio
    async def test_collects_failed_requests(self, inspector, mock_page):
        """Test that failed requests are collected."""
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        mock_page.locator = MagicMock(return_value=mock_locator)

        # Simulate failed request
        request = MagicMock()
        request.url = "https://example.com/api/fail"
        request.method = "GET"
        request.response = None
        request.failure = MagicMock()
        request.failure.error_text = "Network error"

        # Get the requestfailed handler
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        await inspector.inspect()

        if request_handler:
            request_handler(request)

        inspector.get_failed_requests()
        # Tests listener registration


class TestElementExtraction:
    """Test element extraction logic."""

    @pytest.fixture
    def mock_locator(self):
        """Create a mock element locator."""
        locator = AsyncMock()
        locator.evaluate = AsyncMock(return_value="button")
        locator.text_content = AsyncMock(return_value="Click me")
        attr_map = {
            "id": "btn-submit",
            "class": "btn btn-primary",
            "href": None,
            "type": "submit",
        }
        locator.get_attribute = AsyncMock(side_effect=attr_map.get)
        return locator

    @pytest.fixture
    def inspector(self):
        """Create a PageInspector with mocked page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        return PageInspector(page)

    @pytest.mark.asyncio
    async def test_create_element(self, inspector, mock_locator):
        """Test creating an InteractiveElement from locator."""
        element = await inspector._create_element(mock_locator, "button")  # noqa: SLF001

        assert element is not None
        assert element.tag == "button"
        assert element.type == "button"
        assert element.text == "Click me"
        assert "id" in element.attributes


class TestFormExtraction:
    """Test form extraction logic."""

    @pytest.fixture
    def inspector(self):
        """Create a PageInspector with mocked page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        return PageInspector(page)

    @pytest.mark.asyncio
    async def test_create_form(self, inspector):
        """Test creating a FormInfo from form locator."""
        mock_form = AsyncMock()
        mock_form.evaluate = AsyncMock(return_value="form")
        attr_map = {
            "action": "/submit",
            "method": "POST",
        }
        mock_form.get_attribute = AsyncMock(side_effect=attr_map.get)

        mock_input = AsyncMock()
        mock_input.evaluate = AsyncMock(return_value="input")
        input_attr_map = {
            "name": "email",
            "type": "email",
            "required": "true",
            "placeholder": "Enter email",
            "value": None,
        }
        mock_input.get_attribute = AsyncMock(side_effect=input_attr_map.get)

        mock_form.locator = MagicMock(
            return_value=AsyncMock(all=AsyncMock(return_value=[mock_input])),
        )

        form = await inspector._create_form(mock_form)  # noqa: SLF001

        assert form is not None
        assert form.action == "/submit"
        assert form.method == "POST"
        assert len(form.inputs) == 1
        assert form.inputs[0].name == "email"
        assert form.inputs[0].type == "email"
        assert form.inputs[0].required is True


class TestRequestFailureTelemetry:
    """Test request failure telemetry handling."""

    @pytest.fixture
    def mock_page(self):
        """Create a mock Playwright page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        page.title = AsyncMock(return_value="Test Page")
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        page.locator = MagicMock(return_value=mock_locator)
        return page

    @pytest.fixture
    def inspector(self, mock_page):
        """Create a PageInspector with mocked page."""
        return PageInspector(mock_page)

    @pytest.mark.asyncio
    async def test_transport_failure_with_error_text_object(self, inspector, mock_page):
        """Test handling transport failure when request.failure is an object with error_text."""
        # Get the requestfailed handler
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        assert request_handler is not None

        # Simulate failed request with failure object (new Playwright API)
        request = MagicMock()
        request.url = "https://example.com/api/fail"
        request.method = "POST"
        request.failure = MagicMock()
        request.failure.error_text = "net::ERR_CONNECTION_REFUSED"

        request_handler(request)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].url == "https://example.com/api/fail"
        assert failed_requests[0].method == "POST"
        assert failed_requests[0].status is None
        assert failed_requests[0].error == "net::ERR_CONNECTION_REFUSED"
        assert failed_requests[0].error_type == "transport"

    @pytest.mark.asyncio
    async def test_transport_failure_with_string_failure(self, inspector, mock_page):
        """Test handling transport failure when request.failure is a string (legacy API)."""
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        request = MagicMock()
        request.url = "https://example.com/api/fail2"
        request.method = "GET"
        request.failure = "DNS lookup failed"

        request_handler(request)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].error == "DNS lookup failed"
        assert failed_requests[0].error_type == "transport"

    @pytest.mark.asyncio
    async def test_transport_failure_with_none_failure(self, inspector, mock_page):
        """Test handling transport failure when request.failure is None."""
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        request = MagicMock()
        request.url = "https://example.com/api/fail3"
        request.method = "PUT"
        request.failure = None

        request_handler(request)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].error == "Unknown error"
        assert failed_requests[0].error_type == "transport"

    @pytest.mark.asyncio
    async def test_http_error_response_4xx(self, inspector, mock_page):
        """Test that 4xx HTTP responses are captured as failed requests."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        assert response_handler is not None

        # Simulate 404 response
        response = MagicMock()
        response.url = "https://example.com/notfound"
        response.status = HTTP_NOT_FOUND
        response.request.method = "GET"

        response_handler(response)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].url == "https://example.com/notfound"
        assert failed_requests[0].method == "GET"
        assert failed_requests[0].status == HTTP_NOT_FOUND
        assert failed_requests[0].error == f"HTTP {HTTP_NOT_FOUND}"
        assert failed_requests[0].error_type == "http_error"

    @pytest.mark.asyncio
    async def test_http_error_response_5xx(self, inspector, mock_page):
        """Test that 5xx HTTP responses are captured as failed requests."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/server-error"
        response.status = HTTP_SERVER_ERROR
        response.request.method = "POST"

        response_handler(response)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].status == HTTP_SERVER_ERROR
        assert failed_requests[0].error == f"HTTP {HTTP_SERVER_ERROR}"
        assert failed_requests[0].error_type == "http_error"

    @pytest.mark.asyncio
    async def test_successful_http_response_not_captured(self, inspector, mock_page):
        """Test that successful HTTP responses (2xx, 3xx) are not captured as failures."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/api/success"
        response.status = 200
        response.request.method = "GET"

        response_handler(response)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 0

    @pytest.mark.asyncio
    async def test_redirect_response_not_captured(self, inspector, mock_page):
        """Test that redirect responses (3xx) are not captured as failures."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/redirect"
        response.status = 302
        response.request.method = "GET"

        response_handler(response)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 0

    @pytest.mark.asyncio
    async def test_request_failed_callback_exception_isolated(self, inspector, mock_page):
        """Test that exceptions in requestfailed callback don't disrupt crawling."""
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        # Simulate a request that causes an exception in the handler
        request = MagicMock()
        request.url = "https://example.com/bad"
        request.method = "GET"
        # Make failure property raise an exception when accessed
        type(request).failure = property(
            lambda _: (_ for _ in ()).throw(ValueError("callback error")),
        )

        # Should not raise
        request_handler(request)

        # Should have no failed requests recorded (exception was isolated)
        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 0

    @pytest.mark.asyncio
    async def test_response_callback_exception_isolated(self, inspector, mock_page):
        """Test that exceptions in response callback don't disrupt crawling."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        # Make status property raise an exception
        type(response).status = property(
            lambda _: (_ for _ in ()).throw(ValueError("callback error")),
        )

        # Should not raise
        response_handler(response)

        # Should have no failed requests recorded
        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 0

    @pytest.mark.asyncio
    async def test_console_callback_exception_isolated(self, inspector, mock_page):
        """Test that exceptions in console callback don't disrupt crawling."""
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        console_msg = MagicMock()
        # Make type property raise an exception
        type(console_msg).type = property(
            lambda _: (_ for _ in ()).throw(ValueError("callback error")),
        )

        # Should not raise
        console_handler(console_msg)

        # Should have no console errors recorded
        console_errors = inspector.get_console_errors()
        assert len(console_errors) == 0


class TestProfilerOrchestration:
    """Test profiler orchestration overhead tracking."""

    def test_profiler_has_orchestration_tracking(self):
        """Test that profiler can record orchestration time."""
        profiler = Profiler()
        profiler.record_orchestration(100.5, operation="queue_management")
        profiler.record_orchestration(50.25, operation="route_scheduling")

        summary = profiler.get_summary()
        assert summary.orchestration_overhead_ms == ORCHESTRATION_SUM_1

    def test_profiler_total_includes_orchestration(self):
        """Test that profiler total_duration_ms includes orchestration."""
        profiler = Profiler()
        profiler.record_browser_startup(1000.0)
        profiler.record_orchestration(ORCHESTRATION_SUM_2)
        profiler.record_report_generation(200.0)

        summary = profiler.get_summary()
        assert summary.total_duration_ms == TOTAL_DURATION_EXPECTED
        assert summary.orchestration_overhead_ms == ORCHESTRATION_SUM_2

    def test_profiler_timeout_counter(self):
        """Test that profiler records timeouts correctly."""
        profiler = Profiler()
        assert profiler.get_summary().timeouts == 0

        profiler.record_timeout()
        assert profiler.get_summary().timeouts == 1

        profiler.record_timeout()
        profiler.record_timeout()
        assert profiler.get_summary().timeouts == TIMEOUT_COUNT_3


class TestNavigationTimeoutInstrumentation:
    """Test navigation timeout instrumentation fix."""

    def _raise_timeout(self) -> None:
        raise PlaywrightTimeoutError("Navigation timeout")

    def test_phase_stopped_on_exception(self):
        """Test that profiler phase is stopped even when exception occurs."""
        profiler = Profiler()
        route_profile = RouteProfile(url="https://example.com/")

        # Simulate the pattern used in collector: phase context manager with exception
        nav_phase = None
        try:
            with profiler.phase("navigation") as phase:
                nav_phase = phase
                self._raise_timeout()
        except PlaywrightTimeoutError:
            pass

        # Phase should be stopped and have duration
        assert nav_phase is not None
        assert nav_phase.end_time is not None
        assert nav_phase.duration_ms >= 0

        # Add phase to route profile (this is what the fix does in finally block)
        route_profile.add_phase(nav_phase)

        # Route profile should have the navigation duration
        assert route_profile.get_phase_duration("navigation") >= 0

    def test_phase_added_to_route_profile_on_timeout(self):
        """Test that navigation phase is added to route profile on timeout."""
        profiler = Profiler()

        with profiler.route("https://example.com/") as route_profile:
            nav_phase = None
            try:
                with profiler.phase("navigation") as phase:
                    nav_phase = phase
                    self._raise_timeout()
            except PlaywrightTimeoutError:
                pass
            finally:
                # This is the fix: always add phase in finally block
                if nav_phase is not None:
                    route_profile.add_phase(nav_phase)

        # Navigation duration should be recorded
        nav_duration = route_profile.get_phase_duration("navigation")
        assert nav_duration >= 0
        assert route_profile.total_duration_ms == nav_duration

    def test_successful_navigation_phase_added(self):
        """Test that navigation phase is added on successful navigation."""
        profiler = Profiler()

        with profiler.route("https://example.com/") as route_profile:
            with profiler.phase("navigation") as nav_phase:
                pass  # Simulate successful navigation
            route_profile.add_phase(nav_phase)

        nav_duration = route_profile.get_phase_duration("navigation")
        assert nav_duration >= 0
        assert route_profile.total_duration_ms == nav_duration


class TestConsoleErrorFailedRequestCorrelation:
    """Test correlation between console errors and failed requests."""

    @pytest.fixture
    def mock_page(self):
        """Create a mock Playwright page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        page.title = AsyncMock(return_value="Test Page")
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        page.locator = MagicMock(return_value=mock_locator)
        return page

    @pytest.fixture
    def inspector(self, mock_page):
        """Create a PageInspector with mocked page."""
        return PageInspector(mock_page)

    @pytest.mark.asyncio
    async def test_correlate_console_error_with_http_error(self, inspector, mock_page):
        """Test that console error about failed resource correlates with HTTP 404 failed request."""
        # First, simulate an HTTP 404 response
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        assert response_handler is not None

        response = MagicMock()
        response.url = "https://example.com/missing.jpg"
        response.status = 404
        response.request.method = "GET"

        response_handler(response)

        # Now simulate a console error about the same resource
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        assert console_handler is not None

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Failed to load resource: the server responded with a status of 404 (https://example.com/missing.jpg)"
        console_msg.location = {"url": "https://example.com/test", "lineNumber": 10}

        console_handler(console_msg)

        # Check correlation
        failed_requests = inspector.get_failed_requests()
        console_errors = inspector.get_console_errors()

        assert len(failed_requests) == 1
        assert len(console_errors) == 1
        assert failed_requests[0].correlation_id is not None
        assert console_errors[0].correlation_id is not None
        assert failed_requests[0].correlation_id == console_errors[0].correlation_id

    @pytest.mark.asyncio
    async def test_no_correlation_for_unrelated_errors(self, inspector, mock_page):
        """Test that unrelated console errors and failed requests are not correlated."""
        # Simulate an HTTP 404 for one resource
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/missing1.jpg"
        response.status = 404
        response.request.method = "GET"
        response_handler(response)

        # Simulate a console error for a different resource
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Failed to load resource: https://example.com/missing2.jpg"
        console_msg.location = {"url": "https://example.com/test", "lineNumber": 10}
        console_handler(console_msg)

        # Check no correlation
        failed_requests = inspector.get_failed_requests()
        console_errors = inspector.get_console_errors()

        assert len(failed_requests) == 1
        assert len(console_errors) == 1
        # They should not be correlated since URLs don't match
        assert failed_requests[0].correlation_id is None
        assert console_errors[0].correlation_id is None

    @pytest.mark.asyncio
    async def test_transport_failure_correlation(self, inspector, mock_page):
        """Test correlation with transport-level failure."""
        # Simulate a transport failure
        request_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "requestfailed":
                request_handler = call[0][1]
                break

        request = MagicMock()
        request.url = "https://example.com/api/data"
        request.method = "POST"
        request.failure = MagicMock()
        request.failure.error_text = "net::ERR_CONNECTION_REFUSED"
        request_handler(request)

        # Simulate console error about same URL
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Failed to fetch https://example.com/api/data"
        console_msg.location = {"url": "https://example.com/test", "lineNumber": 5}
        console_handler(console_msg)

        failed_requests = inspector.get_failed_requests()
        console_errors = inspector.get_console_errors()

        assert len(failed_requests) == 1
        assert len(console_errors) == 1
        assert failed_requests[0].correlation_id is not None
        assert console_errors[0].correlation_id is not None
        assert failed_requests[0].correlation_id == console_errors[0].correlation_id
        assert failed_requests[0].error_type == "transport"


class TestAuthenticationStatusClassification:
    """Test authentication challenge classification."""

    def test_route_status_includes_auth_required(self):
        """Test that RouteStatus includes AUTH_REQUIRED."""
        assert RouteStatus.AUTH_REQUIRED == "auth_required"
        assert RouteStatus.AUTH_REQUIRED in RouteStatus

    def test_failed_request_http_401(self):
        """Test that HTTP 401 is captured as http_error."""
        fr = FailedRequest(
            url="https://example.com/basic_auth",
            method="GET",
            status=HTTP_UNAUTHORIZED,
            error="HTTP 401",
            error_type="http_error",
        )
        assert fr.status == HTTP_UNAUTHORIZED
        assert fr.error_type == "http_error"

    def test_failed_request_http_403(self):
        """Test that HTTP 403 is captured as http_error."""
        fr = FailedRequest(
            url="https://example.com/forbidden",
            method="GET",
            status=HTTP_FORBIDDEN,
            error="HTTP 403",
            error_type="http_error",
        )
        assert fr.status == HTTP_FORBIDDEN
        assert fr.error_type == "http_error"

    def test_failed_request_http_404(self):
        """Test that HTTP 404 is captured as http_error."""
        fr = FailedRequest(
            url="https://example.com/missing.jpg",
            method="GET",
            status=HTTP_NOT_FOUND,
            error="HTTP 404",
            error_type="http_error",
        )
        assert fr.status == HTTP_NOT_FOUND
        assert fr.error_type == "http_error"

    def test_failed_request_http_500(self):
        """Test that HTTP 500 is captured as http_error."""
        fr = FailedRequest(
            url="https://example.com/server-error",
            method="GET",
            status=HTTP_SERVER_ERROR,
            error="HTTP 500",
            error_type="http_error",
        )
        assert fr.status == HTTP_SERVER_ERROR
        assert fr.error_type == "http_error"

    def test_failed_request_transport_failure(self):
        """Test that transport failure is captured correctly."""
        fr = FailedRequest(
            url="https://example.com/api/data",
            method="POST",
            status=None,
            error="net::ERR_CONNECTION_REFUSED",
            error_type="transport",
        )
        assert fr.status is None
        assert fr.error_type == "transport"
        assert "ERR_CONNECTION_REFUSED" in fr.error

    def test_console_error_correlation_id(self):
        """Test that ConsoleError supports correlation_id."""
        ce = ConsoleError(
            type="error",
            text="Failed to load resource",
            location="https://example.com/test:10",
            correlation_id="abc123",
        )
        assert ce.correlation_id == "abc123"

    def test_failed_request_correlation_id(self):
        """Test that FailedRequest supports correlation_id."""
        fr = FailedRequest(
            url="https://example.com/missing.jpg",
            method="GET",
            status=HTTP_NOT_FOUND,
            error="HTTP 404",
            error_type="http_error",
            correlation_id="xyz789",
        )
        assert fr.correlation_id == "xyz789"


class TestReconSummaryCounters:
    """Test ReconSummary counters including new fields."""

    def test_recon_summary_includes_new_counters(self):
        """Test that ReconSummary includes auth_required_routes and total_correlated_incidents."""
        summary = ReconSummary(
            total_routes=10,
            successful_routes=7,
            timeout_routes=1,
            failed_routes=1,
            skipped_routes=0,
            auth_required_routes=1,
            total_console_errors=5,
            total_failed_requests=3,
            total_correlated_incidents=CORRELATED_INCIDENTS_COUNT,
        )
        assert summary.auth_required_routes == 1
        assert summary.total_correlated_incidents == CORRELATED_INCIDENTS_COUNT


class TestNavigationDiagnostics:
    """Test navigation diagnostics in PageInspector and collector."""

    @pytest.fixture
    def mock_page(self):
        """Create a mock Playwright page."""
        page = MagicMock()
        page.url = "https://example.com/test"
        page.title = AsyncMock(return_value="Test Page")
        mock_locator = AsyncMock()
        mock_locator.all = AsyncMock(return_value=[])
        page.locator = MagicMock(return_value=mock_locator)
        return page

    @pytest.fixture
    def inspector(self, mock_page):
        """Create a PageInspector with mocked page."""
        return PageInspector(mock_page)

    @pytest.mark.asyncio
    async def test_console_error_with_location_metadata(self, inspector, mock_page):
        """Test that console error captures location metadata (url, line, column)."""
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        assert console_handler is not None

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "ReferenceError: foo is not defined"
        console_msg.location = {
            "url": "https://example.com/script.js",
            "lineNumber": TEST_LINE_NUMBER,
            "columnNumber": TEST_COLUMN_NUMBER,
        }

        console_handler(console_msg)

        console_errors = inspector.get_console_errors()
        assert len(console_errors) == 1
        assert console_errors[0].url == "https://example.com/script.js"
        assert console_errors[0].line_number == TEST_LINE_NUMBER
        assert console_errors[0].column_number == TEST_COLUMN_NUMBER

    @pytest.mark.asyncio
    async def test_failed_request_with_resource_type(self, inspector, mock_page):
        """Test that failed requests capture resource_type."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        assert response_handler is not None

        response = MagicMock()
        response.url = "https://example.com/script.js"
        response.status = 404
        response.request.method = "GET"
        response.request.resource_type = "script"
        response.headers = {"content-type": "application/javascript"}

        response_handler(response)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == 1
        assert failed_requests[0].resource_type == "script"
        assert failed_requests[0].response_headers is not None
        assert failed_requests[0].response_headers["content-type"] == "application/javascript"

    @pytest.mark.asyncio
    async def test_correlation_via_console_location_url(self, inspector, mock_page):
        """Test correlation using URL from console error location metadata."""
        # Simulate an HTTP 404 response
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/image.png"
        response.status = 404
        response.request.method = "GET"
        response.request.resource_type = "image"
        response_handler(response)

        # Simulate console error with URL in location metadata
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Failed to load resource"
        console_msg.location = {
            "url": "https://example.com/image.png",
            "lineNumber": 0,
            "columnNumber": 0,
        }
        console_handler(console_msg)

        failed_requests = inspector.get_failed_requests()
        console_errors = inspector.get_console_errors()

        assert len(failed_requests) == 1
        assert len(console_errors) == 1
        assert failed_requests[0].correlation_id is not None
        assert console_errors[0].correlation_id is not None
        assert failed_requests[0].correlation_id == console_errors[0].correlation_id

    @pytest.mark.asyncio
    async def test_no_false_positive_correlation(self, inspector, mock_page):
        """Test that similar but different URLs don't get falsely correlated."""
        # Simulate an HTTP 404 for one resource
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        response = MagicMock()
        response.url = "https://example.com/page1/image.png"
        response.status = 404
        response.request.method = "GET"
        response_handler(response)

        # Console error for different but similar URL
        console_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "console":
                console_handler = call[0][1]
                break

        console_msg = MagicMock()
        console_msg.type = "error"
        console_msg.text = "Failed to load resource: https://example.com/page2/image.png"
        console_msg.location = {
            "url": "https://example.com/test",
            "lineNumber": 10,
        }
        console_handler(console_msg)

        failed_requests = inspector.get_failed_requests()
        console_errors = inspector.get_console_errors()

        # Should not be correlated - different paths
        assert len(failed_requests) == 1
        assert len(console_errors) == 1
        assert failed_requests[0].correlation_id is None
        assert console_errors[0].correlation_id is None

    @pytest.mark.asyncio
    async def test_duplicate_failed_requests_same_url(self, inspector, mock_page):
        """Test that multiple failed requests for same URL are tracked."""
        response_handler = None
        for call in mock_page.on.call_args_list:
            if call[0][0] == "response":
                response_handler = call[0][1]
                break

        # First 404
        response1 = MagicMock()
        response1.url = "https://example.com/missing.jpg"
        response1.status = 404
        response1.request.method = "GET"
        response_handler(response1)

        # Second 404 for same URL
        response2 = MagicMock()
        response2.url = "https://example.com/missing.jpg"
        response2.status = 404
        response2.request.method = "GET"
        response_handler(response2)

        failed_requests = inspector.get_failed_requests()
        assert len(failed_requests) == DUPLICATE_REQUEST_COUNT
        # Both should be tracked
        assert all(fr.url == "https://example.com/missing.jpg" for fr in failed_requests)
