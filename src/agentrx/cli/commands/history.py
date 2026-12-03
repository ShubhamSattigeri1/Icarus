"""History command for AgentRTX."""

import typer
from rich.panel import Panel
from rich.text import Text

from agentrx.cli.utils import console, format_table, print_error, print_info, print_success
from agentrx.storage import get_database
from agentrx.storage.models import Run
from agentrx.storage.repository import Repository

URL_TRUNCATE = 50
TITLE_TRUNCATE = 40
TEXT_TRUNCATE = 30
ELEMENT_DISPLAY_LIMIT = 10
MAX_ROUTES_DISPLAY = 20


def history_command(
    limit: int = typer.Option(10, "--limit", "-l", help="Number of runs to show"),
    run_id: str | None = typer.Option(None, "--run", "-r", help="Show details for specific run ID"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Show detailed information"),
    cleanup_stale: bool = typer.Option(
        False,
        "--cleanup-stale",
        help="Clean up stale sessions before showing history",
    ),
) -> None:
    """Show history of previous runs with optional detail view."""
    db = get_database()
    repo = Repository(db)

    if cleanup_stale:
        cleaned = repo.cleanup_stale_sessions()
        if cleaned > 0:
            print_success(f"Cleaned up {cleaned} stale session(s)")

    if run_id:
        run = repo.get_run(run_id)
        if not run:
            print_error(f"Run not found: {run_id}")
            raise typer.Exit(1)

        _print_run_details(run, repo, verbose)
        return

    runs = repo.get_runs(limit=limit)
    total = repo.get_run_count()

    if not runs:
        print_info("No runs found. Run 'agentrx discover <url>' to start.")
        return

    rows = [
        [
            run.id[:8],
            run.base_url[:URL_TRUNCATE] + ("..." if len(run.base_url) > URL_TRUNCATE else ""),
            f"[{_get_status_style(run.status.value)}]{run.status.value}[/{_get_status_style(run.status.value)}]",
            run.started_at.strftime("%Y-%m-%d %H:%M:%S"),
            f"{run.duration_seconds:.2f}s" if run.duration_seconds else "N/A",
        ]
        for run in runs
    ]

    table = format_table(
        ["Run ID", "URL", "Status", "Started", "Duration"],
        rows,
        title=f"Run History (showing {len(runs)} of {total})",
    )
    console.print(table)

    if total > limit:
        print_info(f"Use '--limit {total}' to show all runs")


def _get_status_style(status: str) -> str:
    """Get the Rich color style for a run status."""
    return {
        "completed": "green",
        "failed": "red",
        "running": "yellow",
        "interrupted": "magenta",
    }.get(status, "white")


def _print_run_details(run: Run, repo: Repository, verbose: bool) -> None:
    """Print detailed information for a specific run."""
    status_style = _get_status_style(run.status.value)

    details = Text()
    details.append("Run ID: ", style="bold")
    details.append(f"{run.id}\n")
    details.append("URL: ", style="bold")
    details.append(f"{run.base_url}\n")
    details.append("Status: ", style="bold")
    details.append(f"{run.status.value}", style=status_style)
    details.append("\nStarted: ", style="bold")
    details.append(f"{run.started_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
    if run.completed_at:
        details.append("Completed: ", style="bold")
        details.append(f"{run.completed_at.strftime('%Y-%m-%d %H:%M:%S')}\n")
    if run.duration_seconds:
        details.append("Duration: ", style="bold")
        details.append(f"{run.duration_seconds:.2f}s\n")
    if run.error_message:
        details.append("Error: ", style="bold red")
        details.append(f"{run.error_message}\n")

    console.print(Panel(details, title="Run Details", border_style="blue"))

    pages = repo.get_pages_for_run(run.id)
    if not pages:
        print_info("No pages recorded for this run.")
        return

    rows = [
        [
            str(page.depth),
            page.url[:URL_TRUNCATE] + ("..." if len(page.url) > URL_TRUNCATE else ""),
            page.title[:TITLE_TRUNCATE] + ("..." if len(page.title) > TITLE_TRUNCATE else "")
            if page.title
            else "N/A",
            str(len(repo.get_elements_for_page(str(page.id)))),
            str(len(repo.get_errors_for_page(str(page.id)))),
            str(len(repo.get_failed_requests_for_page(str(page.id)))),
        ]
        for page in pages
    ]

    table = format_table(
        ["Depth", "URL", "Title", "Elements", "Errors", "Failed Reqs"],
        rows,
        title=f"Pages ({len(pages)} total)",
    )
    console.print(table)

    if verbose:
        for page in pages:
            elements = repo.get_elements_for_page(str(page.id))
            if elements:
                elem_rows = [
                    [
                        elem.type,
                        elem.tag,
                        elem.selector[:TITLE_TRUNCATE]
                        + ("..." if len(elem.selector) > TITLE_TRUNCATE else ""),
                        (elem.text[:TEXT_TRUNCATE] + "...")
                        if elem.text and len(elem.text) > TEXT_TRUNCATE
                        else (elem.text or ""),
                    ]
                    for elem in elements[:ELEMENT_DISPLAY_LIMIT]
                ]
                elem_table = format_table(
                    ["Type", "Tag", "Selector", "Text"],
                    elem_rows,
                    title=f"Elements on {page.url} (showing {min(len(elements), ELEMENT_DISPLAY_LIMIT)} of {len(elements)})",
                )
                console.print(elem_table)
