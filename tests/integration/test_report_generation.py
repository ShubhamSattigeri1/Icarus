"""Integration tests for report generation."""

import asyncio
import json
from datetime import UTC, datetime

import pytest

from agentrx import __version__
from agentrx.config import AgentRXSettings
from agentrx.recon.models import (
    ConsoleError,
    DiscoveredRoute,
    FailedRequest,
    FormInfo,
    InputInfo,
    InteractiveElement,
    ReconReport,
    ReconSummary,
)
from agentrx.reporting.generator import ReportGenerator
from agentrx.reporting.html.renderer import HTMLRenderer
from agentrx.reporting.json.renderer import JSONRenderer

DURATION_SECONDS_TEST = 5.0
HTTP_NOT_FOUND = 404
TOTAL_ELEMENTS_EXPECTED = 2


class TestReportGeneration:
    """Integration tests for report generation."""

    @pytest.fixture
    def test_settings(self, tmp_path):
        return AgentRXSettings(
            output_dir=tmp_path / "output",
            save_screenshots=False,
        )

    @pytest.fixture
    def sample_report(self):
        """Create a sample report for testing."""
        return ReconReport(
            base_url="https://example.com",
            started_at=datetime(2024, 1, 1, 12, 0, 0, tzinfo=UTC),
            completed_at=datetime(2024, 1, 1, 12, 0, 5, tzinfo=UTC),
            duration_seconds=DURATION_SECONDS_TEST,
            routes=[
                DiscoveredRoute(
                    url="https://example.com/",
                    title="Home Page",
                    depth=0,
                    elements=[
                        InteractiveElement(
                            selector="#btn",
                            tag="button",
                            type="button",
                            text="Click Me",
                            attributes={"id": "btn", "class": "btn-primary"},
                        ),
                        InteractiveElement(
                            selector="a[href='/about']",
                            tag="a",
                            type="link",
                            text="About Us",
                            attributes={"href": "/about"},
                        ),
                    ],
                    forms=[
                        FormInfo(
                            selector="#contact-form",
                            action="/contact",
                            method="POST",
                            inputs=[
                                InputInfo(
                                    selector="#email",
                                    name="email",
                                    type="email",
                                    required=True,
                                    placeholder="Enter email",
                                ),
                            ],
                        ),
                    ],
                    headings=[],
                    console_errors=[
                        ConsoleError(
                            type="error",
                            text="Failed to load resource",
                            location="https://example.com/script.js:10",
                        ),
                    ],
                    failed_requests=[
                        FailedRequest(
                            url="https://example.com/api/data",
                            method="GET",
                            status=HTTP_NOT_FOUND,
                            error="Not Found",
                        ),
                    ],
                    screenshot=None,
                ),
            ],
            summary=ReconSummary(
                total_routes=1,
                total_elements=2,
                total_forms=1,
                total_inputs=1,
                total_console_errors=1,
                total_failed_requests=1,
                max_depth_reached=0,
            ),
        )

    def test_json_renderer(self, sample_report, tmp_path):
        """Test JSON report rendering."""
        renderer = JSONRenderer()
        output_path = tmp_path / "test_report.json"

        result_path = renderer.render(sample_report, output_path)

        assert result_path == output_path
        assert output_path.exists()

        # Verify JSON content
        with output_path.open(encoding="utf-8") as f:
            data = json.load(f)

        assert data["base_url"] == "https://example.com"
        assert data["duration_seconds"] == DURATION_SECONDS_TEST
        assert len(data["routes"]) == 1
        assert data["summary"]["total_routes"] == 1
        assert data["summary"]["total_elements"] == TOTAL_ELEMENTS_EXPECTED

    def test_html_renderer(self, sample_report, tmp_path):
        """Test HTML report rendering."""
        renderer = HTMLRenderer()
        output_path = tmp_path / "test_report.html"

        result_path = renderer.render(sample_report, output_path)

        assert result_path == output_path
        assert output_path.exists()

        # Verify HTML content
        content = output_path.read_text(encoding="utf-8")

        assert "AgentRTX Reconnaissance Report" in content
        assert "https://example.com" in content
        assert "Home Page" in content
        assert "Click Me" in content
        assert "About Us" in content
        assert "/contact" in content
        assert "email" in content
        assert "Failed to load resource" in content
        assert str(HTTP_NOT_FOUND) in content

    def test_html_renderer_shows_current_version(self, sample_report, tmp_path):
        """Test the HTML footer reports the installed package version."""
        renderer = HTMLRenderer()
        output_path = tmp_path / "test_report_version.html"

        renderer.render(sample_report, output_path)
        content = output_path.read_text(encoding="utf-8")

        assert f"v{__version__}" in content
        assert "0.1.0" not in content

    def test_report_generator(self, test_settings, sample_report, tmp_path):  # noqa: ARG002
        """Test report generator orchestrates both formats."""
        generator = ReportGenerator(test_settings)

        paths = asyncio.run(generator.generate(sample_report, "both"))

        assert "json" in paths
        assert "html" in paths
        assert paths["json"].exists()
        assert paths["html"].exists()

    def test_report_generator_json_only(self, test_settings, sample_report, tmp_path):  # noqa: ARG002
        """Test report generator with JSON only."""
        generator = ReportGenerator(test_settings)

        paths = asyncio.run(generator.generate(sample_report, "json"))

        assert "json" in paths
        assert "html" not in paths
        assert paths["json"].exists()

    def test_report_generator_html_only(self, test_settings, sample_report, tmp_path):  # noqa: ARG002
        """Test report generator with HTML only."""
        generator = ReportGenerator(test_settings)

        paths = asyncio.run(generator.generate(sample_report, "html"))

        assert "html" in paths
        assert "json" not in paths
        assert paths["html"].exists()
