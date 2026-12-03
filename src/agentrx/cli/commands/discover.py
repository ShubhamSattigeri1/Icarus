"""Discover command for AgentRTX."""

import logging
import traceback
from pathlib import Path
from time import perf_counter
from typing import Annotated

import typer

from agentrx.cli.utils import (
    console,
    create_progress,
    format_table,
    print_error,
    print_info,
    print_success,
    run_async,
)
from agentrx.config import get_settings
from agentrx.exceptions import BrowserError, ReconError
from agentrx.recon import ReconCollector, ReconReport
from agentrx.reporting import ReportGenerator
from agentrx.storage import get_database, init_database
from agentrx.storage.models import RunStatus
from agentrx.storage.repository import Repository
from agentrx.utils.profiling import get_profiler, reset_profiler
from agentrx.utils.url import validate_url

URL_TRUNCATE = 60
TITLE_TRUNCATE = 40
MAX_ROUTES_DISPLAY = 20


def discover_command(  # noqa: PLR0912, PLR0913, PLR0917, B008, PLR0915
    url: str = typer.Argument(..., help="URL to discover"),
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
    """Discover routes and interactive elements for a website."""
    settings = get_settings()

    if output_dir:
        settings.output_dir = output_dir

    validation = validate_url(url)
    if not validation.is_valid:
        print_error(f"Invalid URL: {validation.error}")
        raise typer.Exit(1) from None

    normalized_url = validation.normalized_url
    if normalized_url is None:
        print_error("Failed to normalize URL")
        raise typer.Exit(1) from None

    url = normalized_url
    if not quiet:
        print_info(f"Starting discovery for: [cyan]{url}[/cyan]")

    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    reset_profiler()

    init_database()

    db = get_database()
    repo = Repository(db)
    run = repo.create_run(
        url,
        {
            "headless": headless,
            "max_routes": max_routes,
            "max_depth": max_depth,
        },
    )

    profiler = get_profiler()

    try:
        collector = ReconCollector(settings)
        collector.set_headless(headless)
        collector.set_limits(max_routes, max_depth)

        async def run_discovery() -> ReconReport:
            return await collector.collect(url)

        if quiet:
            report = run_async(run_discovery())

            generator = ReportGenerator(settings)

            # Time report generation
            report_gen_start = perf_counter()
            report_paths = run_async(generator.generate(report, output_format))
            profiler.record_report_generation((perf_counter() - report_gen_start) * 1000)
        else:
            with create_progress() as progress:
                task = progress.add_task("Discovering routes...", total=None)

                report = run_async(run_discovery())

                progress.update(task, description="Generating reports...")

                generator = ReportGenerator(settings)

                # Time report generation
                report_gen_start = perf_counter()
                report_paths = run_async(generator.generate(report, output_format))
                profiler.record_report_generation((perf_counter() - report_gen_start) * 1000)

        # Time persistence
        persist_start = perf_counter()
        repo.complete_run(str(run.id), RunStatus.COMPLETED, report.duration_seconds)
        profiler.record_persistence((perf_counter() - persist_start) * 1000)

        if not quiet:
            print_success(f"Discovery completed in {report.duration_seconds:.2f}s")
            print_info(f"Routes discovered: [bold]{len(report.routes)}[/bold]")
            print_info(f"  Successful: [green]{report.summary.successful_routes}[/green]")
            print_info(f"  Timed out: [yellow]{report.summary.timeout_routes}[/yellow]")
            print_info(f"  Failed: [red]{report.summary.failed_routes}[/red]")
            print_info(f"  Skipped: [blue]{report.summary.skipped_routes}[/blue]")
            print_info(f"  Auth required: [magenta]{report.summary.auth_required_routes}[/magenta]")
            print_info(f"Elements found: [bold]{report.summary.total_elements}[/bold]")
            print_info(f"Forms found: [bold]{report.summary.total_forms}[/bold]")
            print_info(f"Console errors: [bold]{report.summary.total_console_errors}[/bold]")
            print_info(f"Failed requests: [bold]{report.summary.total_failed_requests}[/bold]")
            print_info(
                f"Correlated incidents: [bold]{report.summary.total_correlated_incidents}[/bold]",
            )

            if report_paths.get("json"):
                print_success(f"JSON report: [cyan]{report_paths['json']}[/cyan]")
            if report_paths.get("html"):
                print_success(f"HTML report: [cyan]{report_paths['html']}[/cyan]")

            _print_summary_table(report)

            # Print profiling summary
            profiler.print_summary()

    except BrowserError as e:
        repo.complete_run(str(run.id), RunStatus.FAILED, 0, str(e))
        print_error(f"Browser error: {e}")
        raise typer.Exit(1) from e
    except ReconError as e:
        repo.complete_run(str(run.id), RunStatus.FAILED, 0, str(e))
        print_error(f"Reconnaissance error: {e}")
        raise typer.Exit(1) from e
    except Exception as e:
        repo.complete_run(str(run.id), RunStatus.FAILED, 0, str(e))
        print_error(f"Unexpected error: {e}")
        if verbose:
            console.print(traceback.format_exc())
        raise typer.Exit(1) from e


def _print_summary_table(report: ReconReport) -> None:
    """Print a summary table of discovered routes."""
    if not report.routes:
        return

    rows = [
        [
            str(route.depth),
            route.url[:URL_TRUNCATE] + ("..." if len(route.url) > URL_TRUNCATE else ""),
            route.title[:TITLE_TRUNCATE] + ("..." if len(route.title) > TITLE_TRUNCATE else "")
            if route.title
            else "N/A",
            str(len(route.elements)),
            str(len(route.forms)),
            route.status.value,
        ]
        for route in report.routes[:MAX_ROUTES_DISPLAY]
    ]

    table = format_table(
        ["Depth", "URL", "Title", "Elements", "Forms", "Status"],
        rows,
        title=f"Discovered Routes (showing {min(len(report.routes), MAX_ROUTES_DISPLAY)} of {len(report.routes)})",
    )
    console.print(table)
