"""Main CLI entry point for AgentRTX."""

import logging

import typer

from agentrx import __version__

from .commands import cleanup, discover, history, init, test
from .utils import console

app = typer.Typer(
    name="agentrx",
    help="AgentRTX - Autonomous AI-powered product testing CLI",
    add_completion=False,
    rich_markup_mode="rich",
    no_args_is_help=True,
)

app.command(name="init", help="Initialize AgentRTX configuration and output directories")(
    init.init_command,
)
app.command(name="discover", help="Discover routes and interactive elements for a website")(
    discover.discover_command,
)
app.command(name="test", help="Run reconnaissance and browser diagnostics (alias for discover)")(
    test.test_command,
)
app.command(name="history", help="Show history of previous runs")(history.history_command)
app.command(name="cleanup", help="Clean up stale sessions and temporary data")(
    cleanup.cleanup_command,
)
app.command(name="stale", help="List stale sessions")(cleanup.get_stale_runs_command)


@app.callback()
def main_callback(
    ctx: typer.Context,
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output"),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress non-error output"),
) -> None:
    """AgentRTX - Autonomous AI-powered product testing CLI."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet

    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"AgentRTX version [bold]{__version__}[/bold]")
        raise typer.Exit


@app.command(name="version", help="Show version information")
def version(
    show_version: bool = typer.Option(True, "--version", callback=version_callback, is_eager=True),
) -> None:
    pass


if __name__ == "__main__":
    app()
