"""Unit tests for CLI utilities (console/UTF-8 handling and progress bar)."""

import sys
from unittest.mock import patch

from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn

from agentrx.cli.utils import _supports_utf8, create_progress


class TestUtf8Detection:
    """Tests for the UTF-8 capability detection helper."""

    def test_non_windows_always_supports_utf8(self):
        """Non-Windows platforms are assumed to support UTF-8."""
        with patch.object(sys, "platform", "linux"):
            assert _supports_utf8() is True

    def test_windows_with_pythonioencoding_utf8(self):
        """An explicit PYTHONIOENCODING=utf-8 enables UTF-8 output."""
        with (
            patch.object(sys, "platform", "win32"),
            patch.dict("os.environ", {"PYTHONIOENCODING": "UTF-8"}),
        ):
            assert _supports_utf8() is True

    def test_windows_without_utf8_returns_false(self, monkeypatch):
        """Windows without a UTF-8 code page reports no UTF-8 support."""
        monkeypatch.delenv("PYTHONIOENCODING", raising=False)
        with (
            patch.object(sys, "platform", "win32"),
            patch("agentrx.cli.utils.subprocess.run") as mock_run,
        ):
            mock_run.return_value = type("Result", (), {"stdout": "Active code page: 437"})()
            assert _supports_utf8() is False

    def test_windows_with_utf8_codepage_returns_true(self, monkeypatch):
        """Windows code page 65001 is detected as UTF-8."""
        monkeypatch.delenv("PYTHONIOENCODING", raising=False)
        with (
            patch.object(sys, "platform", "win32"),
            patch("agentrx.cli.utils.subprocess.run") as mock_run,
        ):
            mock_run.return_value = type("Result", (), {"stdout": "Active code page: 65001"})()
            assert _supports_utf8() is True


class TestCreateProgress:
    """Tests for the progress bar construction."""

    def _columns(self, progress: Progress) -> list[object]:
        return list(progress.columns)

    def test_ascii_progress_without_spinner_on_legacy_windows(self):
        """Legacy Windows consoles get an ASCII-only progress bar (no spinner)."""
        with (
            patch.object(sys, "platform", "win32"),
            patch("agentrx.cli.utils._supports_utf8", return_value=False),
        ):
            progress = create_progress()
            columns = self._columns(progress)

        assert not any(isinstance(column, SpinnerColumn) for column in columns)
        assert any(isinstance(column, TextColumn) for column in columns)
        assert any(isinstance(column, BarColumn) for column in columns)
        assert any(isinstance(column, TaskProgressColumn) for column in columns)

    def test_spinner_present_when_utf8_supported(self):
        """UTF-8 capable consoles keep the animated spinner."""
        with (
            patch.object(sys, "platform", "win32"),
            patch("agentrx.cli.utils._supports_utf8", return_value=True),
        ):
            progress = create_progress()
            columns = self._columns(progress)

        assert any(isinstance(column, SpinnerColumn) for column in columns)

    def test_spinner_present_on_non_windows(self):
        """Non-Windows platforms keep the animated spinner."""
        with patch.object(sys, "platform", "linux"):
            progress = create_progress()
            columns = self._columns(progress)

        assert any(isinstance(column, SpinnerColumn) for column in columns)
