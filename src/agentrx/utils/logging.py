"""Logging configuration using Loguru."""

import json
import sys
from pathlib import Path
from typing import Any

from loguru import logger

from agentrx.config import get_settings


def setup_logging(
    level: str | None = None,
    log_file: Path | None = None,
    json_format: bool = False,
) -> None:
    """
    Configure Loguru logging for AgentRTX.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR)
        log_file: Optional file path for log output
        json_format: Whether to use JSON format for structured logging
    """
    settings = get_settings()

    log_level = level or settings.log_level
    log_file_path = log_file or settings.log_file

    logger.remove()

    if json_format:

        def json_formatter(record: dict[str, Any]) -> str:
            log_entry = {
                "timestamp": record["time"].isoformat(),
                "level": record["level"].name,
                "logger": record["name"],
                "message": record["message"],
                "module": record["module"],
                "function": record["function"],
                "line": record["line"],
            }
            if record["exception"]:
                log_entry["exception"] = str(record["exception"])
            return json.dumps(log_entry)

        logger.add(sys.stderr, format=json_formatter, level=log_level)  # type: ignore[arg-type]
    else:
        logger.add(
            sys.stderr,
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
                "<level>{message}</level>"
            ),
            level=log_level,
            colorize=True,
        )

    if log_file_path:
        log_file_path.parent.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_file_path,
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
                "{level: <8} | "
                "{name}:{function}:{line} - "
                "{message}"
            ),
            level=log_level,
            rotation="10 MB",
            retention="7 days",
            compression="gz",
        )


def get_logger(name: str | None = None) -> Any:
    """Get a logger instance with optional name."""
    if name:
        return logger.bind(name=name)
    return logger
