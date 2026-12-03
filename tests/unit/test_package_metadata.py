"""Unit tests for packaging metadata consistency."""

import tomllib
from pathlib import Path

import agentrx
from agentrx.config.constants import DEFAULT_USER_AGENT

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PYPROJECT_PATH = PROJECT_ROOT / "pyproject.toml"
EXPECTED_DISTRIBUTION_NAME = "agentrtx"
EXPECTED_CONSOLE_SCRIPT = "agentrx"


def _load_pyproject() -> dict:
    """Load pyproject.toml from the repository root."""
    with PYPROJECT_PATH.open("rb") as handle:
        return tomllib.load(handle)


class TestPackageMetadata:
    """Ensure the declared metadata and the runtime package agree."""

    def test_version_matches_pyproject(self):
        """agentrx.__version__ must match the version declared in pyproject.toml."""
        pyproject = _load_pyproject()
        assert agentrx.__version__ == pyproject["project"]["version"]

    def test_user_agent_contains_current_version(self):
        """The advertised user agent must not advertise a stale version."""
        assert agentrx.__version__ in DEFAULT_USER_AGENT

    def test_distribution_name_is_pypi_available(self):
        """The distribution name must not collide with an existing PyPI project."""
        pyproject = _load_pyproject()
        name = pyproject["project"]["name"]
        assert name == EXPECTED_DISTRIBUTION_NAME
        assert name != "agentrx", "The 'agentrx' name is taken on PyPI by another project"

    def test_console_script_entry_point(self):
        """The console script keeps the 'agentrx' command name."""
        pyproject = _load_pyproject()
        scripts = pyproject["project"]["scripts"]
        assert scripts[EXPECTED_CONSOLE_SCRIPT] == "agentrx.cli.main:app"

    def test_license_is_declared_with_a_license_file(self):
        """The MIT license is declared as an SPDX expression and ships a file."""
        pyproject = _load_pyproject()
        project = pyproject["project"]

        assert project["license"] == "MIT"
        assert project["license-files"] == ["LICENSE"]
        assert (PROJECT_ROOT / "LICENSE").is_file()

    def test_runtime_dependencies_exclude_test_only_packages(self):
        """httpx is only used by the test suite and must not be a runtime dependency."""
        pyproject = _load_pyproject()
        runtime = {
            dep.split(">")[0].split("=")[0].split("[")[0]
            for dep in pyproject["project"]["dependencies"]
        }

        assert "httpx" not in runtime

        dev_group = {
            dep.split(">")[0].split("=")[0].split("[")[0]
            for dep in pyproject["dependency-groups"]["dev"]
        }
        assert "httpx" in dev_group
        assert "python-multipart" in dev_group

    def test_project_urls_are_declared(self):
        """Project URLs are present for the public repository."""
        pyproject = _load_pyproject()
        urls = pyproject["project"]["urls"]

        assert "Homepage" in urls
        assert "Repository" in urls
        assert "Issues" in urls
        assert "Changelog" in urls
