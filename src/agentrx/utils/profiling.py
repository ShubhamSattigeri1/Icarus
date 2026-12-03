"""Profiling utilities for detailed performance analysis."""

import time
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from agentrx.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PhaseTiming:
    """Timing data for a single phase of an operation."""

    name: str
    start_time: float = field(default_factory=time.perf_counter)
    end_time: float | None = None
    duration_ms: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def stop(self) -> float:
        """Stop timing and return duration in milliseconds."""
        self.end_time = time.perf_counter()
        self.duration_ms = (self.end_time - self.start_time) * 1000
        return self.duration_ms

    def elapsed_ms(self) -> float:
        """Get elapsed time in milliseconds (can be called before stop)."""
        end = self.end_time or time.perf_counter()
        return (end - self.start_time) * 1000


@dataclass
class RouteProfile:
    """Complete profiling data for a single route."""

    url: str
    depth: int = 0
    phases: list[PhaseTiming] = field(default_factory=list)
    total_duration_ms: float = 0.0
    element_count: int = 0
    form_count: int = 0
    console_error_count: int = 0
    failed_request_count: int = 0
    screenshot_path: str | None = None
    error: str | None = None

    def add_phase(self, phase: PhaseTiming) -> None:
        """Add a phase timing to this route profile."""
        self.phases.append(phase)

    def get_phase(self, name: str) -> PhaseTiming | None:
        """Get a phase by name."""
        for phase in self.phases:
            if phase.name == name:
                return phase
        return None

    def get_phase_duration(self, name: str) -> float:
        """Get duration of a phase by name in milliseconds."""
        phase = self.get_phase(name)
        return phase.duration_ms if phase else 0.0

    def finalize(self) -> None:
        """Calculate total duration from phases."""
        self.total_duration_ms = sum(p.duration_ms for p in self.phases)


@dataclass
class ProfileSummary:
    """Aggregated profiling summary across all routes."""

    total_routes: int = 0
    total_duration_ms: float = 0.0
    browser_startup_ms: float = 0.0
    context_creation_ms: float = 0.0
    navigation_total_ms: float = 0.0
    inspection_total_ms: float = 0.0
    screenshot_total_ms: float = 0.0
    persistence_total_ms: float = 0.0
    report_generation_ms: float = 0.0
    orchestration_overhead_ms: float = 0.0
    avg_navigation_ms: float = 0.0
    avg_inspection_ms: float = 0.0
    avg_screenshot_ms: float = 0.0
    slowest_routes: list[RouteProfile] = field(default_factory=list)
    total_elements: int = 0
    total_forms: int = 0
    total_console_errors: int = 0
    total_failed_requests: int = 0
    retries: int = 0
    timeouts: int = 0

    def compute_averages(self) -> None:
        """Compute average timings."""
        if self.total_routes > 0:
            self.avg_navigation_ms = self.navigation_total_ms / self.total_routes
            self.avg_inspection_ms = self.inspection_total_ms / self.total_routes
            self.avg_screenshot_ms = self.screenshot_total_ms / self.total_routes


class Profiler:
    """Central profiler for collecting and analyzing performance data."""

    def __init__(self) -> None:
        self._phases: list[PhaseTiming] = []
        self._route_profiles: list[RouteProfile] = []
        self._browser_startup_phase: PhaseTiming | None = None
        self._context_creation_phases: list[PhaseTiming] = []
        self._persistence_phases: list[PhaseTiming] = []
        self._report_generation_phase: PhaseTiming | None = None
        self._orchestration_phases: list[PhaseTiming] = []
        self._current_route: RouteProfile | None = None
        self._retries = 0
        self._timeouts = 0

    @contextmanager
    def phase(self, name: str, **metadata: Any) -> Generator[PhaseTiming, None, None]:
        """Context manager for timing a phase."""
        phase = PhaseTiming(name=name, metadata=metadata)
        self._phases.append(phase)
        try:
            yield phase
        finally:
            phase.stop()

    @contextmanager
    def route(self, url: str, depth: int = 0) -> Generator[RouteProfile, None, None]:
        """Context manager for profiling a route."""
        route_profile = RouteProfile(url=url, depth=depth)
        self._route_profiles.append(route_profile)
        self._current_route = route_profile
        try:
            yield route_profile
        finally:
            route_profile.finalize()
            self._current_route = None

    def record_browser_startup(self, duration_ms: float, **metadata: Any) -> None:
        """Record browser startup time."""
        phase = PhaseTiming(name="browser_startup", duration_ms=duration_ms, metadata=metadata)
        self._browser_startup_phase = phase
        self._phases.append(phase)

    def record_context_creation(self, duration_ms: float, **metadata: Any) -> None:
        """Record context creation time."""
        phase = PhaseTiming(name="context_creation", duration_ms=duration_ms, metadata=metadata)
        self._context_creation_phases.append(phase)
        self._phases.append(phase)

    def record_persistence(self, duration_ms: float, **metadata: Any) -> None:
        """Record database persistence time."""
        phase = PhaseTiming(name="persistence", duration_ms=duration_ms, metadata=metadata)
        self._persistence_phases.append(phase)
        self._phases.append(phase)

    def record_report_generation(self, duration_ms: float, **metadata: Any) -> None:
        """Record report generation time."""
        phase = PhaseTiming(name="report_generation", duration_ms=duration_ms, metadata=metadata)
        self._report_generation_phase = phase
        self._phases.append(phase)

    def record_orchestration(self, duration_ms: float, **metadata: Any) -> None:
        """Record crawl orchestration overhead time."""
        phase = PhaseTiming(name="orchestration", duration_ms=duration_ms, metadata=metadata)
        self._orchestration_phases.append(phase)
        self._phases.append(phase)

    def record_retry(self) -> None:
        """Record a retry."""
        self._retries += 1

    def record_timeout(self) -> None:
        """Record a timeout."""
        self._timeouts += 1

    def get_summary(self) -> ProfileSummary:
        """Generate a profile summary."""
        orchestration_ms = sum(p.duration_ms for p in self._orchestration_phases)
        context_creation_ms = sum(p.duration_ms for p in self._context_creation_phases)
        navigation_total_ms = sum(r.get_phase_duration("navigation") for r in self._route_profiles)
        inspection_total_ms = sum(r.get_phase_duration("inspection") for r in self._route_profiles)
        screenshot_total_ms = sum(r.get_phase_duration("screenshot") for r in self._route_profiles)
        child_phases_ms = (
            context_creation_ms + navigation_total_ms + inspection_total_ms + screenshot_total_ms
        )

        # Orchestration is inclusive (measures entire crawl including child phases).
        # True overhead is orchestration minus child phases (but not less than 0).
        orchestration_overhead_ms = max(0.0, orchestration_ms - child_phases_ms)

        summary = ProfileSummary(
            total_routes=len(self._route_profiles),
            browser_startup_ms=self._browser_startup_phase.duration_ms
            if self._browser_startup_phase
            else 0.0,
            context_creation_ms=context_creation_ms,
            navigation_total_ms=navigation_total_ms,
            inspection_total_ms=inspection_total_ms,
            screenshot_total_ms=screenshot_total_ms,
            persistence_total_ms=sum(p.duration_ms for p in self._persistence_phases),
            report_generation_ms=self._report_generation_phase.duration_ms
            if self._report_generation_phase
            else 0.0,
            orchestration_overhead_ms=orchestration_overhead_ms,
            retries=self._retries,
            timeouts=self._timeouts,
            total_elements=sum(r.element_count for r in self._route_profiles),
            total_forms=sum(r.form_count for r in self._route_profiles),
            total_console_errors=sum(r.console_error_count for r in self._route_profiles),
            total_failed_requests=sum(r.failed_request_count for r in self._route_profiles),
        )

        # Total wall-clock time = browser startup + orchestration (inclusive) + persistence + report generation
        # Do NOT add child phases separately - they are already included in orchestration.
        summary.total_duration_ms = (
            summary.browser_startup_ms
            + orchestration_ms
            + summary.persistence_total_ms
            + summary.report_generation_ms
        )

        summary.compute_averages()

        # Find slowest routes
        sorted_routes = sorted(
            self._route_profiles,
            key=lambda r: r.total_duration_ms,
            reverse=True,
        )
        summary.slowest_routes = sorted_routes[:10]

        return summary

    def print_summary(self) -> None:
        """Print a human-readable profiling summary using logging."""
        summary = self.get_summary()

        logger.info("")  # noqa: PLE1205
        logger.info("=" * 60)  # noqa: PLE1205
        logger.info("PERFORMANCE PROFILING SUMMARY")  # noqa: PLE1205
        logger.info("=" * 60)  # noqa: PLE1205

        logger.info("Total Routes: {}", summary.total_routes)  # noqa: PLE1205
        logger.info(  # noqa: PLE1205
            "Total Duration: {:.2f}ms ({:.2f}s)",
            summary.total_duration_ms,
            summary.total_duration_ms / 1000,
        )
        logger.info("Total Elements: {}", summary.total_elements)  # noqa: PLE1205
        logger.info("Total Forms: {}", summary.total_forms)  # noqa: PLE1205
        logger.info("Total Console Errors: {}", summary.total_console_errors)  # noqa: PLE1205
        logger.info("Total Failed Requests: {}", summary.total_failed_requests)  # noqa: PLE1205
        logger.info("Retries: {}", summary.retries)  # noqa: PLE1205
        logger.info("Timeouts: {}", summary.timeouts)  # noqa: PLE1205

        logger.info("--- Phase Breakdown ---")  # noqa: PLE1205
        logger.info("  Browser Startup:     {:>10.2f}ms", summary.browser_startup_ms)  # noqa: PLE1205
        logger.info("  Context Creation:    {:>10.2f}ms", summary.context_creation_ms)  # noqa: PLE1205
        logger.info("  Navigation (total):  {:>10.2f}ms", summary.navigation_total_ms)  # noqa: PLE1205
        logger.info("  Inspection (total):  {:>10.2f}ms", summary.inspection_total_ms)  # noqa: PLE1205
        logger.info("  Screenshot (total):  {:>10.2f}ms", summary.screenshot_total_ms)  # noqa: PLE1205
        logger.info("  Persistence (total): {:>10.2f}ms", summary.persistence_total_ms)  # noqa: PLE1205
        logger.info("  Report Generation:   {:>10.2f}ms", summary.report_generation_ms)  # noqa: PLE1205
        logger.info("  Orchestration:       {:>10.2f}ms", summary.orchestration_overhead_ms)  # noqa: PLE1205

        logger.info("--- Per-Route Averages ---")  # noqa: PLE1205
        logger.info("  Avg Navigation:  {:>10.2f}ms", summary.avg_navigation_ms)  # noqa: PLE1205
        logger.info("  Avg Inspection:  {:>10.2f}ms", summary.avg_inspection_ms)  # noqa: PLE1205
        logger.info("  Avg Screenshot:  {:>10.2f}ms", summary.avg_screenshot_ms)  # noqa: PLE1205

        logger.info("--- Top 10 Slowest Routes ---")  # noqa: PLE1205
        for i, route in enumerate(summary.slowest_routes, 1):
            nav = route.get_phase_duration("navigation")
            insp = route.get_phase_duration("inspection")
            shot = route.get_phase_duration("screenshot")
            logger.info(  # noqa: PLE1205
                "  {:2d}. {:>8.2f}ms  nav={:>8.2f}  insp={:>8.2f}  shot={:>8.2f}  {}",
                i,
                route.total_duration_ms,
                nav,
                insp,
                shot,
                route.url,
            )

        logger.info("=" * 60)  # noqa: PLE1205


_global_profiler_holder: list[Profiler | None] = [None]


def get_profiler() -> Profiler:
    """Get the global profiler instance."""
    if _global_profiler_holder[0] is None:
        _global_profiler_holder[0] = Profiler()
    profiler = _global_profiler_holder[0]
    assert profiler is not None
    return profiler


def reset_profiler() -> None:
    """Reset the global profiler."""
    _global_profiler_holder[0] = None
