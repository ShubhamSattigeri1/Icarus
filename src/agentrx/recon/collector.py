"""Reconnaissance collector - orchestrates browser, inspection, and crawling."""

import contextlib
from datetime import UTC, datetime
from time import perf_counter

from playwright.async_api import Page as PlaywrightPage
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from agentrx.browser.engine import BrowserEngine
from agentrx.browser.navigator import Navigator
from agentrx.browser.screenshots import capture_screenshot
from agentrx.config import AgentRXSettings
from agentrx.exceptions import BrowserError
from agentrx.utils.profiling import get_profiler
from agentrx.utils.url import normalize_url

from .crawler import RouteCrawler
from .inspector import PageInspector
from .models import (
    DiscoveredRoute,
    ReconReport,
    ReconSummary,
    RouteStatus,
)


class ReconCollector:
    """Orchestrates the full reconnaissance process."""

    def __init__(self, settings: AgentRXSettings):
        self.settings = settings
        self._engine: BrowserEngine | None = None
        self._navigator: Navigator | None = None
        self._headless = True
        self._max_routes = settings.max_routes
        self._max_depth = settings.max_depth

    def set_headless(self, headless: bool) -> None:
        self._headless = headless

    def set_limits(self, max_routes: int, max_depth: int) -> None:
        self._max_routes = max_routes
        self._max_depth = max_depth

    async def collect(self, url: str) -> ReconReport:
        """
        Collect reconnaissance data for a URL.

        Args:
            url: The starting URL

        Returns:
            Complete ReconReport
        """
        started_at = datetime.now(UTC)
        normalized_url = normalize_url(url)

        profiler = get_profiler()

        self._engine = BrowserEngine(
            headless=self._headless,
            viewport_width=self.settings.browser_viewport_width,
            viewport_height=self.settings.browser_viewport_height,
            timeout_ms=self.settings.browser_timeout_ms,
            profiler=profiler,
        )

        self._navigator = Navigator(self.settings.allowed_domains)

        routes: list[DiscoveredRoute] = []

        try:
            async with self._engine as engine:
                crawler = RouteCrawler(
                    base_url=normalized_url,
                    max_routes=self._max_routes,
                    max_depth=self._max_depth,
                    allowed_domains=self.settings.allowed_domains,
                )

                async def page_factory(target_url: str) -> DiscoveredRoute:
                    return await self._process_page(engine, target_url)

                # Time the crawl orchestration (queue management, route scheduling, etc.)
                orchestration_start = perf_counter()
                routes = await crawler.crawl(page_factory)
                profiler.record_orchestration((perf_counter() - orchestration_start) * 1000)

        except Exception as e:
            raise BrowserError(f"Collection failed: {e}") from e
        finally:
            await self._cleanup()

        completed_at = datetime.now(UTC)
        duration = (completed_at - started_at).total_seconds()

        summary = self._compute_summary(routes)

        return ReconReport(
            base_url=normalized_url,
            started_at=started_at,
            completed_at=completed_at,
            duration_seconds=duration,
            routes=routes,
            summary=summary,
        )

    async def _process_page(self, engine: BrowserEngine, url: str) -> DiscoveredRoute:  # noqa: PLR0915
        """Process a single page: navigate, inspect, screenshot.

        Returns a DiscoveredRoute with appropriate status (success/timeout/failed).
        """
        assert self._navigator is not None, "Navigator not initialized"
        if not self._navigator.is_allowed_domain(url):
            return DiscoveredRoute(
                url=url,
                title=None,
                depth=0,
                parent_url=None,
                elements=[],
                forms=[],
                headings=[],
                console_errors=[],
                failed_requests=[],
                screenshot=None,
                navigation_duration_ms=0.0,
                inspection_duration_ms=0.0,
                screenshot_duration_ms=0.0,
                total_duration_ms=0.0,
                status=RouteStatus.FAILED,
                error_type="NavigationError",
                error_message="Domain not allowed",
            )

        profiler = get_profiler()

        # Context creation timing
        context_start = perf_counter()
        context = await engine.new_context()
        profiler.record_context_creation((perf_counter() - context_start) * 1000)

        page = await context.new_page()

        try:
            with profiler.route(url) as route_profile:
                # Navigation timing - ensure phase is added even on timeout/error
                nav_phase = None
                response = None
                nav_exception_type = None
                nav_exception_message = None
                try:
                    with profiler.phase("navigation") as phase:
                        nav_phase = phase
                        response = await page.goto(
                            url,
                            wait_until=self.settings.navigation_wait_until,
                            timeout=self.settings.browser_timeout_ms,
                        )
                except PlaywrightTimeoutError as e:
                    nav_exception_type = "PlaywrightTimeoutError"
                    nav_exception_message = str(e)
                except Exception as e:
                    nav_exception_type = type(e).__name__
                    nav_exception_message = str(e)
                finally:
                    # Always add the navigation phase to route profile
                    if nav_phase is not None:
                        route_profile.add_phase(nav_phase)

                # Navigation diagnostics
                requested_url = url
                final_url = response.url if response else None
                response_received = response is not None
                http_status = response.status if response else None
                wait_until = self.settings.navigation_wait_until

                # Check for authentication challenges (401/403)
                if response and response.status in (401, 403):
                    return DiscoveredRoute(
                        url=url,
                        title=None,
                        depth=0,
                        parent_url=None,
                        elements=[],
                        forms=[],
                        headings=[],
                        console_errors=[],
                        failed_requests=[],
                        screenshot=None,
                        navigation_duration_ms=route_profile.get_phase_duration("navigation"),
                        inspection_duration_ms=0.0,
                        screenshot_duration_ms=0.0,
                        total_duration_ms=route_profile.get_phase_duration("navigation"),
                        status=RouteStatus.AUTH_REQUIRED,
                        error_type="AuthenticationRequired",
                        error_message=f"Authentication required (HTTP {response.status})",
                        # Navigation diagnostics
                        requested_url=requested_url,
                        final_url=final_url,
                        response_received=response_received,
                        http_status=http_status,
                        wait_until=wait_until,
                        navigation_exception_type=nav_exception_type,
                        navigation_exception_message=nav_exception_message,
                    )

                # Check if navigation timed out (no response means timeout)
                if response is None:
                    profiler.record_timeout()
                    return DiscoveredRoute(
                        url=url,
                        title=None,
                        depth=0,
                        parent_url=None,
                        elements=[],
                        forms=[],
                        headings=[],
                        console_errors=[],
                        failed_requests=[],
                        screenshot=None,
                        navigation_duration_ms=route_profile.get_phase_duration("navigation"),
                        inspection_duration_ms=0.0,
                        screenshot_duration_ms=0.0,
                        total_duration_ms=route_profile.get_phase_duration("navigation"),
                        status=RouteStatus.TIMEOUT,
                        error_type="PlaywrightTimeoutError",
                        error_message=f"Navigation timeout after {self.settings.browser_timeout_ms}ms",
                        # Navigation diagnostics
                        requested_url=requested_url,
                        final_url=final_url,
                        response_received=response_received,
                        http_status=http_status,
                        wait_until=wait_until,
                        navigation_exception_type=nav_exception_type,
                        navigation_exception_message=nav_exception_message,
                    )

                inspector = PageInspector(page)

                # Inspection timing
                with profiler.phase("inspection") as inspect_phase:
                    inspection = await inspector.inspect()
                    route_profile.add_phase(inspect_phase)

                screenshot_path = None
                if self.settings.save_screenshots:
                    with profiler.phase("screenshot") as shot_phase:
                        screenshot_path = await self._capture_page_screenshot(page, url)
                        route_profile.add_phase(shot_phase)

                route_profile.element_count = len(inspection.elements)
                route_profile.form_count = len(inspection.forms)
                route_profile.console_error_count = len(inspection.console_errors)
                route_profile.failed_request_count = len(inspection.failed_requests)
                route_profile.screenshot_path = screenshot_path

                total_duration_ms = (
                    route_profile.get_phase_duration("navigation")
                    + route_profile.get_phase_duration("inspection")
                    + route_profile.get_phase_duration("screenshot")
                )

                return DiscoveredRoute(
                    url=inspection.url,
                    title=inspection.title,
                    elements=inspection.elements,
                    forms=inspection.forms,
                    headings=inspection.headings,
                    console_errors=inspection.console_errors,
                    failed_requests=inspection.failed_requests,
                    screenshot=screenshot_path,
                    navigation_duration_ms=route_profile.get_phase_duration("navigation"),
                    inspection_duration_ms=route_profile.get_phase_duration("inspection"),
                    screenshot_duration_ms=route_profile.get_phase_duration("screenshot"),
                    total_duration_ms=total_duration_ms,
                    status=RouteStatus.SUCCESS,
                    # Navigation diagnostics
                    requested_url=requested_url,
                    final_url=final_url,
                    response_received=response_received,
                    http_status=http_status,
                    wait_until=wait_until,
                    navigation_exception_type=nav_exception_type,
                    navigation_exception_message=nav_exception_message,
                )

        except Exception as e:
            return DiscoveredRoute(
                url=url,
                title=None,
                depth=0,
                parent_url=None,
                elements=[],
                forms=[],
                headings=[],
                console_errors=[],
                failed_requests=[],
                screenshot=None,
                navigation_duration_ms=0.0,
                inspection_duration_ms=0.0,
                screenshot_duration_ms=0.0,
                total_duration_ms=0.0,
                status=RouteStatus.FAILED,
                error_type=type(e).__name__,
                error_message=str(e),
                # Navigation diagnostics
                requested_url=url,
                final_url=None,
                response_received=False,
                http_status=None,
                wait_until=self.settings.navigation_wait_until,
                navigation_exception_type=type(e).__name__,
                navigation_exception_message=str(e),
            )
        finally:
            await context.close()

    async def _capture_page_screenshot(self, page: PlaywrightPage, url: str) -> str | None:
        """Capture screenshot for a page."""
        try:
            safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in url)
            safe_name = safe_name[:100]
            timestamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
            filename = f"{safe_name}_{timestamp}.{self.settings.screenshot_format}"

            output_dir = self.settings.output_dir / "screenshots"
            output_dir.mkdir(parents=True, exist_ok=True)

            filepath = output_dir / filename

            await capture_screenshot(page, filepath, full_page=True)
            return str(filepath)
        except Exception:
            return None

    def _compute_summary(self, routes: list[DiscoveredRoute]) -> ReconSummary:
        """Compute summary statistics from routes."""
        total_elements = sum(len(r.elements) for r in routes)
        total_forms = sum(len(r.forms) for r in routes)
        total_inputs = sum(len(f.inputs) for r in routes for f in r.forms)
        total_console_errors = sum(len(r.console_errors) for r in routes)
        total_failed_requests = sum(len(r.failed_requests) for r in routes)

        # Calculate correlated incidents: console errors and failed requests that share a correlation_id
        correlation_ids: set[str] = set()
        for route in routes:
            for ce in route.console_errors:
                if ce.correlation_id:
                    correlation_ids.add(ce.correlation_id)
            for fr in route.failed_requests:
                if fr.correlation_id:
                    correlation_ids.add(fr.correlation_id)

        total_correlated_incidents = len(correlation_ids)
        max_depth = max((r.depth for r in routes), default=0)

        successful_routes = sum(1 for r in routes if r.status == RouteStatus.SUCCESS)
        timeout_routes = sum(1 for r in routes if r.status == RouteStatus.TIMEOUT)
        failed_routes = sum(1 for r in routes if r.status == RouteStatus.FAILED)
        skipped_routes = sum(1 for r in routes if r.status == RouteStatus.SKIPPED)
        auth_required_routes = sum(1 for r in routes if r.status == RouteStatus.AUTH_REQUIRED)

        return ReconSummary(
            total_routes=len(routes),
            total_elements=total_elements,
            total_forms=total_forms,
            total_inputs=total_inputs,
            total_console_errors=total_console_errors,
            total_failed_requests=total_failed_requests,
            total_correlated_incidents=total_correlated_incidents,
            max_depth_reached=max_depth,
            successful_routes=successful_routes,
            timeout_routes=timeout_routes,
            failed_routes=failed_routes,
            skipped_routes=skipped_routes,
            auth_required_routes=auth_required_routes,
        )

    async def _cleanup(self) -> None:
        """Clean up browser resources."""
        if self._engine:
            with contextlib.suppress(Exception):
                await self._engine.close()
            self._engine = None
