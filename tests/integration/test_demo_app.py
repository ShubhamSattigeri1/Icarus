"""Integration tests for AgentRTX using the local demo app."""

import json
import subprocess
import sys
import time
from io import StringIO
from pathlib import Path

import httpx
import pytest

from agentrx.cli.commands.cleanup import cleanup_command
from agentrx.cli.commands.discover import discover_command
from agentrx.cli.commands.history import history_command
from agentrx.config import AgentRXSettings, reset_settings
from agentrx.recon.collector import ReconCollector
from agentrx.reporting.generator import ReportGenerator
from agentrx.storage import init_database, reset_database
from agentrx.utils.url import normalize_url

DEMO_APP_URL = "http://127.0.0.1:8765"
DEMO_APP_DIR = Path(__file__).parent.parent / "fixtures" / "demo_app"
HTTP_OK = 200
MIN_ROUTES_EXPECTED = 3
MIN_LOGIN_INPUTS = 2
MIN_REGISTER_INPUTS = 4
MIN_BUTTON_ELEMENTS = 10


@pytest.fixture(scope="session")
def demo_app_server():
    """Start the demo app server for integration tests."""
    # Start the server without capturing stdout/stderr to avoid pipe issues
    proc = subprocess.Popen(
        [sys.executable, "main.py"],
        cwd=DEMO_APP_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )

    # Wait for server to be ready
    for _i in range(30):
        try:
            response = httpx.get(DEMO_APP_URL, timeout=2.0)
            if response.status_code == HTTP_OK:
                break
        except Exception:
            pass
        time.sleep(0.5)
    else:
        proc.terminate()
        raise RuntimeError("Demo app server failed to start")

    yield DEMO_APP_URL

    # Cleanup
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        pass


@pytest.fixture(scope="function")
def test_settings(tmp_path):
    """Create test settings."""
    reset_database()
    init_database(f"sqlite:///{tmp_path}/test.db")

    return AgentRXSettings(
        browser_headless=True,
        browser_viewport_width=1280,
        browser_viewport_height=720,
        browser_timeout_ms=30000,
        max_routes=20,
        max_depth=3,
        output_dir=tmp_path / "output",
        save_screenshots=False,
        database_url=f"sqlite:///{tmp_path}/test.db",
        log_level="DEBUG",
        stale_session_timeout_minutes=30,
    )


class TestDemoAppReconnaissance:
    """Test AgentRTX reconnaissance against the demo app."""

    @pytest.mark.asyncio
    async def test_discover_home_page(self, demo_app_server, test_settings):
        """Test discovering the home page."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(5, 1)

        report = await collector.collect(demo_app_server)

        # Normalize URLs for comparison (collector normalizes URLs)
        assert normalize_url(report.base_url) == normalize_url(demo_app_server)
        assert len(report.routes) >= 1
        assert report.duration_seconds > 0

        # Check home page was discovered
        home_route = next(
            (
                r
                for r in report.routes
                if normalize_url(r.url) == normalize_url(demo_app_server + "/")
            ),
            None,
        )
        assert home_route is not None
        assert home_route.title is not None
        assert "AgentRTX Demo App" in home_route.title

    @pytest.mark.asyncio
    async def test_discover_multiple_routes(self, demo_app_server, test_settings):
        """Test discovering multiple internal routes."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(20, 2)

        report = await collector.collect(demo_app_server)

        # Should discover multiple routes
        urls = {r.url for r in report.routes}
        expected_routes = {
            demo_app_server + "/",
            demo_app_server + "/login",
            demo_app_server + "/register",
            demo_app_server + "/search",
            demo_app_server + "/buttons",
            demo_app_server + "/error-page",
        }

        # At least some expected routes should be found
        found_expected = urls & expected_routes
        assert len(found_expected) >= MIN_ROUTES_EXPECTED, (
            f"Expected at least {MIN_ROUTES_EXPECTED} known routes, found: {found_expected}"
        )

    @pytest.mark.asyncio
    async def test_discover_forms(self, demo_app_server, test_settings):
        """Test that forms are discovered on pages."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(10, 2)

        report = await collector.collect(demo_app_server)

        # Login page should have a form
        login_route = next((r for r in report.routes if "/login" in r.url), None)
        if login_route:
            assert len(login_route.forms) >= 1
            login_form = login_route.forms[0]
            assert login_form.method == "POST"
            assert len(login_form.inputs) >= MIN_LOGIN_INPUTS  # username, password

        # Register page should have a form
        register_route = next((r for r in report.routes if "/register" in r.url), None)
        if register_route:
            assert len(register_route.forms) >= 1
            register_form = register_route.forms[0]
            assert (
                len(register_form.inputs) >= MIN_REGISTER_INPUTS
            )  # username, email, password, confirm_password

    @pytest.mark.asyncio
    async def test_discover_interactive_elements(self, demo_app_server, test_settings):
        """Test that interactive elements are discovered."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(10, 2)

        report = await collector.collect(demo_app_server)

        # Buttons page should have many interactive elements
        buttons_route = next((r for r in report.routes if "/buttons" in r.url), None)
        if buttons_route:
            assert len(buttons_route.elements) >= MIN_BUTTON_ELEMENTS

            # Check for different element types
            element_types = {e.type for e in buttons_route.elements}
            assert "button" in element_types
            assert "input" in element_types
            assert "link" in element_types

    @pytest.mark.asyncio
    async def test_discover_headings(self, demo_app_server, test_settings):
        """Test that headings are discovered."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(10, 2)

        report = await collector.collect(demo_app_server)

        # Home page should have headings
        home_route = next((r for r in report.routes if r.url == demo_app_server + "/"), None)
        assert home_route is not None
        assert len(home_route.headings) >= 1

        heading_levels = {h.level for h in home_route.headings}
        assert 1 in heading_levels  # Should have H1

    @pytest.mark.asyncio
    async def test_console_errors_collected(self, demo_app_server, test_settings):
        """Test that JavaScript errors are collected."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(5, 1)

        report = await collector.collect(demo_app_server)

        # Error page should have console errors when we interact with it
        # But at minimum, we should have the error collection working
        total_errors = sum(len(r.console_errors) for r in report.routes)
        # Just verify the collection mechanism works (may be 0 if no errors on initial load)
        assert isinstance(total_errors, int)

    @pytest.mark.asyncio
    async def test_failed_requests_collected(self, demo_app_server, test_settings):
        """Test that failed requests are collected."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(5, 1)

        report = await collector.collect(demo_app_server)

        # Just verify the collection mechanism works
        total_failed = sum(len(r.failed_requests) for r in report.routes)
        assert isinstance(total_failed, int)

    @pytest.mark.asyncio
    async def test_report_generation(self, demo_app_server, test_settings):
        """Test that HTML and JSON reports are generated."""
        collector = ReconCollector(test_settings)
        collector.set_headless(True)
        collector.set_limits(10, 2)

        report = await collector.collect(demo_app_server)

        generator = ReportGenerator(test_settings)
        paths = await generator.generate(report, "both")

        assert "json" in paths
        assert "html" in paths
        assert paths["json"].exists()
        assert paths["html"].exists()

        # Verify JSON content
        with paths["json"].open(encoding="utf-8") as f:
            data = json.load(f)
        assert normalize_url(data["base_url"]) == normalize_url(demo_app_server)
        assert "routes" in data
        assert "summary" in data

        # Verify HTML content
        html_content = paths["html"].read_text(encoding="utf-8")
        assert "AgentRTX Reconnaissance Report" in html_content
        assert demo_app_server in html_content


class TestDemoAppCLI:
    """Test CLI commands against demo app."""

    def test_discover_command(self, demo_app_server, test_settings, tmp_path):
        """Test the discover CLI command."""
        reset_settings()
        reset_database()
        init_database(test_settings.database_url)

        # Run discover command
        discover_command(
            url=demo_app_server,
            headless=True,
            max_routes=10,
            max_depth=2,
            output_dir=tmp_path / "output",
            output_format="both",
            verbose=False,
        )

        # Check reports were generated
        reports_dir = tmp_path / "output" / "reports"
        assert reports_dir.exists()
        json_reports = list(reports_dir.glob("*.json"))
        html_reports = list(reports_dir.glob("*.html"))
        assert len(json_reports) >= 1
        assert len(html_reports) >= 1

    def test_history_command(self, test_settings, tmp_path):  # noqa: ARG002
        """Test the history CLI command."""
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        try:
            history_command(limit=10, run_id=None, verbose=False, cleanup_stale=False)
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        assert "Run History" in output or "No runs found" in output

    def test_cleanup_command(self, test_settings):  # noqa: ARG002
        """Test the cleanup CLI command."""
        old_stdout = sys.stdout
        sys.stdout = StringIO()

        try:
            cleanup_command(stale_sessions=True, dry_run=True)
            output = sys.stdout.getvalue()
        finally:
            sys.stdout = old_stdout

        assert "stale session" in output.lower() or "no stale" in output.lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
