#!/usr/bin/env python3
"""Script to install Playwright browsers."""

import logging
import subprocess
import sys

logger = logging.getLogger(__name__)


def main() -> int:
    """Install Playwright Chromium."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logger.info("Installing Playwright Chromium...")

    try:
        result = subprocess.run(
            [sys.executable, "-m", "playwright", "install", "chromium"],
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info(result.stdout)
        logger.info("[OK] Playwright Chromium installed successfully")
    except subprocess.CalledProcessError as e:
        logger.exception(f"[ERROR] Failed to install Playwright: {e.stderr}")
        return 1
    except FileNotFoundError:
        logger.exception("[ERROR] Playwright not found. Install with: uv add playwright")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
