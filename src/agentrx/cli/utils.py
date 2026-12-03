"""CLI utilities for AgentRTX."""

import asyncio
import os
import subprocess
import sys
from collections.abc import Coroutine
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table


def _supports_utf8() -> bool:
    """Check if the terminal supports UTF-8 output."""
    if sys.platform != "win32":
        return True
    # On Windows, check for UTF-8 code page or explicit env var
    codepage = os.environ.get("PYTHONIOENCODING", "").lower()
    if codepage == "utf-8":
        return True
    # Check active code page
    try:
        result = subprocess.run(["chcp"], check=False, capture_output=True, text=True, shell=True)
        if "65001" in result.stdout:  # UTF-8 code page
            return True
    except Exception:
        pass
    return False


# Configure console for Windows compatibility
if sys.platform == "win32" and not _supports_utf8():
    # Use legacy Windows mode with ASCII-only output
    console = Console(force_terminal=True, legacy_windows=True)
else:
    console = Console()


def run_async(coro: Coroutine[Any, Any, Any]) -> Any:
    """
    Run an async coroutine in a sync context.

    Args:
        coroutine: The coroutine to run

    Returns:
        The result of the coroutine
    """
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(coro)


def print_success(message: str) -> None:
    """Print a success message."""
    console.print(f"[green][OK][/green] {message}")


def print_error(message: str) -> None:
    """Print an error message."""
    console.print(f"[red][ERROR][/red] {message}")


def print_warning(message: str) -> None:
    """Print a warning message."""
    console.print(f"[yellow][WARN][/yellow] {message}")


def print_info(message: str) -> None:
    """Print an info message."""
    console.print(f"[blue][INFO][/blue] {message}")


def print_panel(title: str, content: str, style: str = "blue") -> None:
    """Print a panel with title and content."""
    console.print(Panel(content, title=title, border_style=style))


def create_progress() -> Progress:
    """Create a progress bar for long-running operations."""
    # Use ASCII spinner on Windows without UTF-8 support
    if sys.platform == "win32" and not _supports_utf8():
        return Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
        )
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    )


def format_table(headers: list[str], rows: list[list[str]], title: str | None = None) -> Table:
    """Create a formatted table."""
    table = Table(title=title, show_header=True, header_style="bold magenta")
    for header in headers:
        table.add_column(header)
    for row in rows:
        table.add_row(*row)
    return table
