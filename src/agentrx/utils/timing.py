"""Timing utilities for measuring execution duration."""

import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from types import TracebackType

SECONDS_PER_MINUTE = 60
SECONDS_PER_HOUR = 3600
MILLISECONDS_PER_SECOND = 1000


@dataclass
class Timer:
    """Simple timer for measuring execution time."""

    start_time: float = field(default_factory=time.perf_counter)
    end_time: float | None = None

    def stop(self) -> float:
        """Stop the timer and return elapsed time in seconds."""
        self.end_time = time.perf_counter()
        return self.elapsed()

    def elapsed(self) -> float:
        """Get elapsed time in seconds."""
        end = self.end_time or time.perf_counter()
        return end - self.start_time

    def __enter__(self) -> "Timer":
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.stop()


@contextmanager
def measure_time() -> Generator[Timer, None, None]:
    """Context manager for measuring execution time."""
    timer = Timer()
    try:
        yield timer
    finally:
        timer.stop()


def format_duration(seconds: float) -> str:
    """
    Format duration in human-readable format.

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted string (e.g., "1.23s", "1m 30.5s", "1h 2m 3s")
    """
    if seconds < 1:
        return f"{seconds * MILLISECONDS_PER_SECOND:.1f}ms"
    if seconds < SECONDS_PER_MINUTE:
        return f"{seconds:.2f}s"
    if seconds < SECONDS_PER_HOUR:
        minutes = int(seconds // SECONDS_PER_MINUTE)
        remaining_seconds = seconds % SECONDS_PER_MINUTE
        return f"{minutes}m {remaining_seconds:.1f}s"
    hours = int(seconds // SECONDS_PER_HOUR)
    minutes = int((seconds % SECONDS_PER_HOUR) // SECONDS_PER_MINUTE)
    remaining_seconds = seconds % SECONDS_PER_MINUTE
    return f"{hours}h {minutes}m {remaining_seconds:.1f}s"
