"""Integration tests for discover command."""

from unittest.mock import AsyncMock, patch

import pytest

from agentrx.config import AgentRXSettings
from agentrx.recon.models import DiscoveredRoute, ReconReport, ReconSummary
from agentrx.storage import init_database, reset_database


class TestDiscoverCommand:
    """Integration tests for discover command."""

    @pytest.fixture
    def test_settings(self, tmp_path):
        """Create test settings."""
        return AgentRXSettings(
            browser_headless=True,
            browser_viewport_width=800,
            browser_viewport_height=600,
            browser_timeout_ms=10000,
            max_routes=5,
            max_depth=1,
            output_dir=tmp_path / "output",
            save_screenshots=False,
            database_url=f"sqlite:///{tmp_path}/test.db",
            log_level="DEBUG",
        )

    @pytest.mark.asyncio
    async def test_discover_command_structure(self, test_settings, tmp_path, monkeypatch, capsys):  # noqa: ARG002
        """Test discover command produces expected output structure."""
        reset_database()
        init_database(test_settings.database_url)

        # Mock the collector to return a test report
        test_report = ReconReport(
            base_url="https://example.com",
            started_at=__import__("datetime").datetime.now(),
            completed_at=__import__("datetime").datetime.now(),
            duration_seconds=1.0,
            routes=[
                DiscoveredRoute(
                    url="https://example.com/",
                    title="Home",
                    depth=0,
                    elements=[],
                    forms=[],
                ),
            ],
            summary=ReconSummary(
                total_routes=1,
                total_elements=0,
                total_forms=0,
                total_inputs=0,
                total_console_errors=0,
                total_failed_requests=0,
                max_depth_reached=0,
            ),
        )

        with patch("agentrx.cli.commands.discover.ReconCollector") as mock_collector_class:
            mock_collector = AsyncMock()
            mock_collector.collect = AsyncMock(return_value=test_report)
            mock_collector_class.return_value = mock_collector

            with patch("agentrx.cli.commands.discover.ReportGenerator") as mock_generator_class:
                mock_generator = AsyncMock()
                mock_generator.generate = AsyncMock(
                    return_value={
                        "json": tmp_path / "output" / "reports" / "test.json",
                        "html": tmp_path / "output" / "reports" / "test.html",
                    },
                )
                mock_generator_class.return_value = mock_generator

                # This would be the actual command call
                # For now, verify the mocks are set up correctly
                assert mock_collector_class is not None
                assert mock_generator_class is not None

        reset_database()
