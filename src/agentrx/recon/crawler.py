"""Route crawler for discovering internal routes."""

from collections import deque
from collections.abc import Awaitable, Callable
from urllib.parse import urlparse

from agentrx.utils.profiling import get_profiler
from agentrx.utils.url import is_allowed_domain, is_internal_link, join_url, normalize_url

from .models import DiscoveredRoute, RouteStatus

PageFactory = Callable[[str], Awaitable[DiscoveredRoute]]


class RouteCrawler:
    """Crawls a website to discover internal routes using BFS."""

    def __init__(
        self,
        base_url: str,
        max_routes: int = 50,
        max_depth: int = 3,
        allowed_domains: list[str] | None = None,
    ):
        self.base_url = base_url
        self.max_routes = max_routes
        self.max_depth = max_depth
        self.allowed_domains = allowed_domains or []
        self.base_domain = urlparse(base_url).netloc.lower()

        self._visited: set[str] = set()
        self._queue: deque[tuple[str, int, str | None]] = deque()
        self._routes: list[DiscoveredRoute] = []
        self._successful_routes_count = 0

    async def crawl(self, page_factory: PageFactory) -> list[DiscoveredRoute]:
        """
        Crawl the website starting from base_url.

        Args:
            page_factory: Async function that takes a URL and returns a DiscoveredRoute

        Returns:
            List of discovered routes (including failed ones)
        """
        self._queue.append((self.base_url, 0, None))

        while self._queue and len(self._routes) < self.max_routes:
            url, depth, parent_url = self._queue.popleft()

            normalized = normalize_url(url)
            if normalized in self._visited:
                continue

            if depth > self.max_depth:
                continue

            if not self._should_crawl(normalized, depth):
                continue

            self._visited.add(normalized)

            try:
                route = await page_factory(normalized)
                route.depth = depth
                route.parent_url = parent_url
                self._routes.append(route)

                if route.status == RouteStatus.SUCCESS:
                    self._successful_routes_count += 1
                    if depth < self.max_depth:
                        await self._enqueue_links(route, depth + 1, normalized)

            except Exception as e:
                # Create a failed route entry and continue crawling
                failed_route = self._create_failed_route(normalized, depth, parent_url, e)
                self._routes.append(failed_route)
                # Continue to next route in queue

        return self._routes

    def _create_failed_route(
        self,
        url: str,
        depth: int,
        parent_url: str | None,
        error: Exception,
    ) -> DiscoveredRoute:
        """Create a failed route entry from an exception."""

        error_type = type(error).__name__
        error_message = str(error)

        # Determine status based on error type
        if "timeout" in error_message.lower() or "TimeoutError" in error_type:
            status = RouteStatus.TIMEOUT
            get_profiler().record_timeout()
        else:
            status = RouteStatus.FAILED

        return DiscoveredRoute(
            url=url,
            title=None,
            depth=depth,
            parent_url=parent_url,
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
            status=status,
            error_type=error_type,
            error_message=error_message,
        )

    def _should_crawl(self, url: str, depth: int) -> bool:
        """Check if a URL should be crawled."""
        if len(self._routes) >= self.max_routes:
            return False

        if depth > self.max_depth:
            return False

        return is_allowed_domain(url, self.allowed_domains)

    async def _enqueue_links(
        self,
        route: DiscoveredRoute,
        next_depth: int,
        parent_url: str,
    ) -> None:
        """Enqueue links found on the page."""
        for element in route.elements:
            if element.type == "link" and element.attributes.get("href"):
                href = element.attributes["href"]
                absolute = join_url(route.url, href)

                if (
                    absolute
                    and absolute not in self._visited
                    and is_internal_link(self.base_url, href, self.allowed_domains)
                ):
                    self._queue.append((absolute, next_depth, parent_url))

    @property
    def visited_count(self) -> int:
        return len(self._visited)

    @property
    def routes_count(self) -> int:
        return len(self._routes)
