"""Pytest configuration and fixtures."""

import asyncio
import shutil
import tempfile
from pathlib import Path

import pytest

from agentrx.config import AgentRXSettings, reset_settings
from agentrx.storage import init_database, reset_database


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    tmpdir = tempfile.mkdtemp()
    yield Path(tmpdir)
    shutil.rmtree(tmpdir, ignore_errors=True)


@pytest.fixture
def sample_pages_dir():
    """Path to sample HTML pages for testing."""
    return Path(__file__).parent / "fixtures" / "sample_pages"


@pytest.fixture
def test_settings(temp_dir, monkeypatch):
    """Create test settings with temporary directories."""
    reset_settings()

    monkeypatch.setenv("AGENTRX_OUTPUT_DIR", str(temp_dir / "output"))
    monkeypatch.setenv("AGENTRX_DATABASE_URL", f"sqlite:///{temp_dir}/test.db")
    monkeypatch.setenv("AGENTRX_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("AGENTRX_BROWSER_HEADLESS", "true")
    monkeypatch.setenv("AGENTRX_MAX_ROUTES", "10")
    monkeypatch.setenv("AGENTRX_MAX_DEPTH", "2")

    return AgentRXSettings()


@pytest.fixture
def test_db(test_settings):
    """Create a test database."""
    reset_database()
    db = init_database(test_settings.database_url)
    yield db
    reset_database()
