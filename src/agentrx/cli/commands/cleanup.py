"""Cleanup command for AgentRTX."""

import typer

from agentrx.cli.utils import print_info, print_success
from agentrx.storage import get_database
from agentrx.storage.repository import Repository


def _extract_int(value: int | None | object) -> int | None:
    """Extract int value from Typer OptionInfo or return as-is."""
    if value is None:
        return None
    # Handle typer OptionInfo objects
    if hasattr(value, "default"):
        default_val = getattr(value, "default", None)
        if default_val is None or isinstance(default_val, int):
            return default_val
        return None
    if isinstance(value, int):
        return value
    return None


def cleanup_command(
    stale_sessions: bool = typer.Option(
        True,
        "--stale-sessions/--no-stale-sessions",
        help="Clean up stale sessions",
    ),
    timeout_minutes: int | None = typer.Option(
        None,
        "--timeout",
        "-t",
        help="Override stale session timeout in minutes",
    ),
    dry_run: bool = typer.Option(
        False,
        "--dry-run",
        help="Show what would be cleaned without making changes",
    ),
) -> None:
    """Clean up stale sessions and other temporary data."""
    timeout = _extract_int(timeout_minutes)
    db = get_database()
    repo = Repository(db)

    if stale_sessions:
        if dry_run:
            stale_runs = repo.get_stale_runs(timeout)
            if stale_runs:
                print_info(f"Would clean up {len(stale_runs)} stale session(s):")
                for run in stale_runs:
                    print_info(f"  - {run.id[:8]} ({run.base_url}) started at {run.started_at}")
            else:
                print_info("No stale sessions found")
        else:
            cleaned = repo.cleanup_stale_sessions(timeout)
            if cleaned > 0:
                print_success(f"Cleaned up {cleaned} stale session(s)")
            else:
                print_info("No stale sessions found")


def get_stale_runs_command(
    timeout_minutes: int | None = typer.Option(
        None,
        "--timeout",
        "-t",
        help="Override stale session timeout in minutes",
    ),
) -> None:
    """List stale sessions without cleaning them."""
    timeout = _extract_int(timeout_minutes)
    db = get_database()
    repo = Repository(db)

    stale_runs = repo.get_stale_runs(timeout)
    if stale_runs:
        print_info(f"Found {len(stale_runs)} stale session(s):")
        for run in stale_runs:
            print_info(f"  - {run.id[:8]} ({run.base_url}) started at {run.started_at}")
    else:
        print_info("No stale sessions found")
