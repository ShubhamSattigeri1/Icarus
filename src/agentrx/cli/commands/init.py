"""Init command for AgentRTX."""

import subprocess
from pathlib import Path

import typer

from agentrx.cli.utils import print_error, print_info, print_panel, print_success, print_warning
from agentrx.config import get_settings
from agentrx.storage import init_database


def init_command(  # noqa: PLR0913, B008
    config_path: Path | None = typer.Option(None, "--config", "-c", help="Path to config file"),  # noqa: B008
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing configuration"),  # noqa: B008
    install_browsers: bool = typer.Option(
        True,
        "--install-browsers/--no-install-browsers",
        help="Install Playwright browsers",
    ),  # noqa: B008
) -> None:
    """Initialize AgentRTX configuration and output directories."""
    settings = get_settings()

    print_info("Initializing AgentRTX...")

    output_dir = settings.output_dir
    if output_dir.exists() and not force:
        print_warning(f"Output directory already exists: {output_dir}")
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "screenshots").mkdir(exist_ok=True)
        (output_dir / "reports").mkdir(exist_ok=True)
        print_success(f"Created output directory: {output_dir}")

    if config_path:
        if config_path.exists() and not force:
            print_error(f"Config file already exists: {config_path}")
            raise typer.Exit(1)

        env_content = f"""# AgentRTX Configuration
# Browser settings
AGENTRX_BROWSER_HEADLESS=true
AGENTRX_BROWSER_VIEWPORT_WIDTH=1280
AGENTRX_BROWSER_VIEWPORT_HEIGHT=720
AGENTRX_BROWSER_TIMEOUT_MS=30000

# Crawler settings
AGENTRX_MAX_ROUTES=50
AGENTRX_MAX_DEPTH=3
# AGENTRX_ALLOWED_DOMAINS=example.com,test.com

# Output settings
AGENTRX_OUTPUT_DIR={output_dir}
AGENTRX_SAVE_SCREENSHOTS=true
AGENTRX_SCREENSHOT_FORMAT=png

# Database
AGENTRX_DATABASE_URL=sqlite:///{output_dir}/agentrx.db

# Logging
AGENTRX_LOG_LEVEL=INFO
# AGENTRX_LOG_FILE={output_dir}/agentrx.log
"""
        config_path.write_text(env_content)
        print_success(f"Created config file: {config_path}")

    print_info("Initializing database...")
    init_database()
    print_success("Database initialized")

    if install_browsers:
        print_info("Installing Playwright browsers...")
        try:
            result = subprocess.run(
                ["playwright", "install", "chromium"],
                capture_output=True,
                text=True,
                timeout=300,
                check=False,
            )
            if result.returncode == 0:
                print_success("Playwright Chromium installed")
            else:
                print_warning(f"Playwright install had issues: {result.stderr}")
        except FileNotFoundError:
            print_error("Playwright not found. Run 'uv run playwright install chromium' manually.")
        except Exception as e:
            print_warning(f"Could not install browsers automatically: {e}")

    print_panel(
        "Initialization Complete",
        f"Output directory: [cyan]{output_dir}[/cyan]\n"
        f"Database: [cyan]{settings.database_url}[/cyan]\n\n"
        "Next steps:\n"
        "  [bold]agentrx discover https://example.com[/bold]  - Discover routes\n"
        "  [bold]agentrx test https://example.com[/bold]      - Run tests\n"
        "  [bold]agentrx history[/bold]                       - View history",
        style="green",
    )
