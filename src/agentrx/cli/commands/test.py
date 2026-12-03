"""Test command for AgentRTX (alias for discover in Phase 1)."""

from pathlib import Path
from typing import Annotated

import typer

from .discover import discover_command


def test_command(  # noqa: PLR0913, PLR0917, B008
    url: str = typer.Argument(..., help="URL to test"),
    headless: bool = typer.Option(True, "--headless/--headed", help="Run browser in headless mode"),  # noqa: B008
    max_routes: int = typer.Option(50, "--max-routes", "-r", help="Maximum routes to discover"),  # noqa: B008
    max_depth: int = typer.Option(3, "--max-depth", "-d", help="Maximum crawl depth"),  # noqa: B008
    output_dir: Path | None = typer.Option(None, "--output", "-o", help="Output directory"),  # noqa: B008
    output_format: str = typer.Option(
        "both",
        "--format",
        "-f",
        help="Output format: json, html, both",
    ),  # noqa: B008
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),  # noqa: B008
    quiet: Annotated[bool, typer.Option("--quiet", "-q", help="Suppress progress output")] = False,
) -> None:
    """Run reconnaissance and browser diagnostics (alias for discover in Phase 1)."""
    discover_command(
        url=url,
        headless=headless,
        max_routes=max_routes,
        max_depth=max_depth,
        output_dir=output_dir,
        output_format=output_format,
        verbose=verbose,
        quiet=quiet,
    )
