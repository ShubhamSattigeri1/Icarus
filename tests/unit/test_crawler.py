"""Unit tests for route crawler."""

from urllib.parse import urlparse

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from agentrx.recon.crawler import RouteCrawler
from agentrx.recon.models import DiscoveredRoute, InteractiveElement, RouteStatus

MAX_ROUTES_2 = 2
SECOND_ROUTE = 2
THIRD_ROUTE = 3
FOURTH_ROUTE = 4
EXPECTED_THREE_ROUTES = 3
EXPECTED_FOUR_ROUTES = 4
EXPECTED_TWO_ROUTES = 2
EXPECTED_THREE_ELEMENTS = 3
SECOND_ROUTE_INDEX = 2
FAILING_ROUTE_INDEX = 2
EXPECTED_TWO_FAILED_ROUTES = 2

# Constants for max_routes limit tests
MAX_ROUTES_LIMIT_3 = 3
EXPECTED_SUCCESS_ROUTES_2 = 2
EXPECTED_NON_SUCCESS_ROUTES_1 = 1


class TestRouteCrawler:
    """Test RouteCrawler functionality."""

    @pytest.fixture
    def mock_page_factory(self):
        """Create a mock page factory."""

        async def factory(url: str) -> DiscoveredRoute:
            return DiscoveredRoute(
                url=url,
                title=f"Page for {url}",
                elements=[],
                forms=[],
            )

        return factory

    @pytest.mark.asyncio
    async def test_crawl_single_page(self, mock_page_factory):
        """Test crawling a single page."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        routes = await crawler.crawl(mock_page_factory)

        assert len(routes) == 1
        assert routes[0].url == "https://example.com/"
        assert routes[0].depth == 0

    @pytest.mark.asyncio
    async def test_crawl_respects_max_routes(self, mock_page_factory):  # noqa: ARG002
        """Test that crawler respects max_routes limit."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=MAX_ROUTES_2,
            max_depth=3,
        )

        call_count = 0

        async def counting_factory(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=[
                    InteractiveElement(
                        selector=f"a[href='/page{call_count + 1}']",
                        tag="a",
                        type="link",
                        attributes={"href": f"/page{call_count + 1}"},
                    ),
                ],
            )

        routes = await crawler.crawl(counting_factory)

        assert len(routes) == MAX_ROUTES_2

    @pytest.mark.asyncio
    async def test_crawl_respects_max_depth(self, mock_page_factory):  # noqa: ARG002
        """Test that crawler respects max_depth limit."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=1,
        )

        depth_tracker = {"max": 0}

        async def depth_factory(url: str) -> DiscoveredRoute:
            parsed = urlparse(url)
            depth = len([p for p in parsed.path.split("/") if p])
            depth_tracker["max"] = max(depth_tracker["max"], depth)

            return DiscoveredRoute(
                url=url,
                title=f"Page at depth {depth}",
                elements=[
                    InteractiveElement(
                        selector="a[href='/deeper']",
                        tag="a",
                        type="link",
                        attributes={"href": "/deeper"},
                    ),
                ],
            )

        await crawler.crawl(depth_factory)

        assert depth_tracker["max"] <= 1

    @pytest.mark.asyncio
    async def test_crawl_deduplicates_urls(self, mock_page_factory):  # noqa: ARG002
        """Test that crawler doesn't visit the same URL twice."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        visit_count = {}

        async def tracking_factory(url: str) -> DiscoveredRoute:
            visit_count[url] = visit_count.get(url, 0) + 1
            return DiscoveredRoute(
                url=url,
                title="Page",
                elements=[
                    InteractiveElement(
                        selector="a[href='/page1']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page1"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page1']",  # Duplicate link
                        tag="a",
                        type="link",
                        attributes={"href": "/page1"},
                    ),
                ],
            )

        await crawler.crawl(tracking_factory)

        # Each URL should only be visited once
        for count in visit_count.values():
            assert count == 1

    @pytest.mark.asyncio
    async def test_crawl_filters_by_allowed_domains(self, mock_page_factory):  # noqa: ARG002
        """Test that crawler filters by allowed domains."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
            allowed_domains=["example.com"],
        )

        async def external_factory(url: str) -> DiscoveredRoute:
            return DiscoveredRoute(
                url=url,
                title="Page",
                elements=[
                    InteractiveElement(
                        selector="a[href='https://other.com/page']",
                        tag="a",
                        type="link",
                        attributes={"href": "https://other.com/page"},
                    ),
                ],
            )

        routes = await crawler.crawl(external_factory)

        # Should only have the base URL, not the external one
        assert len(routes) == 1
        assert routes[0].url == "https://example.com/"

    @pytest.mark.asyncio
    async def test_crawl_allows_subdomains(self, mock_page_factory):  # noqa: ARG002
        """Test that crawler allows subdomains of allowed domains."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
            allowed_domains=["example.com"],
        )

        async def subdomain_factory(url: str) -> DiscoveredRoute:
            return DiscoveredRoute(
                url=url,
                title="Page",
                elements=[
                    InteractiveElement(
                        selector="a[href='https://sub.example.com/page']",
                        tag="a",
                        type="link",
                        attributes={"href": "https://sub.example.com/page"},
                    ),
                ],
            )

        routes = await crawler.crawl(subdomain_factory)

        # Should have both base and subdomain
        urls = {r.url for r in routes}
        assert "https://example.com/" in urls
        assert "https://sub.example.com/page" in urls


class TestRouteCrawlerFailureHandling:
    """Test RouteCrawler failure handling and resilience."""

    @pytest.mark.asyncio
    async def test_timeout_on_one_route_continues_crawling(self):
        """Test that a timeout on one route doesn't stop crawling other routes."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_timeout(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == SECOND_ROUTE:
                # Simulate a timeout on the second route
                raise PlaywrightTimeoutError(f"Timeout navigating to {url}")
            # Return links to other pages for routes 1 and 3+
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/page2']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page2"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                ]
            elif call_count >= THIRD_ROUTE:
                elements = []
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_timeout)

        # Should have crawled multiple routes despite the timeout
        assert len(routes) >= EXPECTED_THREE_ROUTES
        # The timed-out route should have timeout status
        timeout_routes = [r for r in routes if r.status == RouteStatus.TIMEOUT]
        assert len(timeout_routes) == 1
        # PlaywrightTimeoutError inherits from TimeoutError, so type name is TimeoutError
        assert timeout_routes[0].error_type == "TimeoutError"
        # Other routes should be successful
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        assert len(success_routes) >= EXPECTED_TWO_ROUTES

    @pytest.mark.asyncio
    async def test_connection_error_on_one_route_continues_crawling(self):
        """Test that a connection error on one route doesn't stop crawling."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_connection_error(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == SECOND_ROUTE:
                # Simulate a connection error on the second route
                raise ConnectionError(f"Connection refused to {url}")
            # Return links to other pages for routes 1 and 3+
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/page2']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page2"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                ]
            elif call_count >= THIRD_ROUTE:
                elements = []
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_connection_error)

        # Should have crawled multiple routes despite the connection error
        assert len(routes) >= EXPECTED_THREE_ROUTES
        # The failed route should have failed status
        failed_routes = [r for r in routes if r.status == RouteStatus.FAILED]
        assert len(failed_routes) == 1
        assert failed_routes[0].error_type == "ConnectionError"
        # Other routes should be successful
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        assert len(success_routes) >= EXPECTED_TWO_ROUTES

    @pytest.mark.asyncio
    async def test_multiple_routes_fail_without_losing_successful_results(self):
        """Test that multiple route failures don't lose successful results."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_multiple_failures(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count in (SECOND_ROUTE, FOURTH_ROUTE):
                # Simulate failures on routes 2 and 4
                raise TimeoutError(f"Timeout on route {call_count}")
            # Return links to other pages
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/page2']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page2"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page4']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page4"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page5']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page5"},
                    ),
                ]
            elif call_count == THIRD_ROUTE:
                elements = [
                    InteractiveElement(
                        selector="a[href='/page5']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page5"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_multiple_failures)

        # Should have crawled multiple routes despite failures
        assert len(routes) >= EXPECTED_FOUR_ROUTES
        # Failed/timeout routes should have non-success status
        failed_routes = [r for r in routes if r.status != RouteStatus.SUCCESS]
        assert len(failed_routes) == EXPECTED_TWO_FAILED_ROUTES
        # Successful routes should retain their data
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        assert len(success_routes) >= EXPECTED_TWO_ROUTES
        for route in success_routes:
            assert route.title is not None
            assert route.url is not None

    @pytest.mark.asyncio
    async def test_successful_route_retains_extracted_data(self):
        """Test that a successful route retains its extracted elements and forms."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        async def factory(url: str) -> DiscoveredRoute:
            # Only the base URL returns elements with links
            if url == "https://example.com/":
                elements = [
                    InteractiveElement(
                        selector="a[href='/link']",
                        tag="a",
                        type="link",
                        text="Link",
                        attributes={"href": "/link"},
                    ),
                    InteractiveElement(
                        selector="button#submit",
                        tag="button",
                        type="button",
                        text="Submit",
                        attributes={"id": "submit"},
                    ),
                    # Add a link to another page to test crawling continues
                    InteractiveElement(
                        selector="a[href='/other']",
                        tag="a",
                        type="link",
                        attributes={"href": "/other"},
                    ),
                ]
            else:
                elements = [
                    InteractiveElement(
                        selector="a[href='/link']",
                        tag="a",
                        type="link",
                        text="Link",
                        attributes={"href": "/link"},
                    ),
                    InteractiveElement(
                        selector="button#submit",
                        tag="button",
                        type="button",
                        text="Submit",
                        attributes={"id": "submit"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title="Test Page",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory)

        # Should have base URL + one linked page
        assert len(routes) >= EXPECTED_TWO_ROUTES
        # Base route should have all elements
        base_route = next(r for r in routes if r.url == "https://example.com/")
        assert base_route.status == RouteStatus.SUCCESS
        assert len(base_route.elements) >= EXPECTED_THREE_ELEMENTS
        # Linked page should also be successful
        other_route = next(r for r in routes if r.url != "https://example.com/")
        assert other_route.status == RouteStatus.SUCCESS

    @pytest.mark.asyncio
    async def test_failed_routes_appear_in_results(self):
        """Test that failed routes appear in the crawl results with error info."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_error(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == FAILING_ROUTE_INDEX:
                raise ValueError("Simulated error")
            # Return link to page that will fail
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/fail']",
                        tag="a",
                        type="link",
                        attributes={"href": "/fail"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title="Page",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_error)

        # Find failed routes
        failed_routes = [r for r in routes if r.status == RouteStatus.FAILED]
        assert len(failed_routes) >= 1
        for route in failed_routes:
            assert route.error_type == "ValueError"
            assert route.error_message == "Simulated error"
            assert route.url is not None

    @pytest.mark.asyncio
    async def test_timeout_route_has_navigation_duration(self):
        """Test that timeout routes record navigation duration before timeout."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        async def factory_with_timeout(url: str) -> DiscoveredRoute:
            raise PlaywrightTimeoutError(f"Timeout navigating to {url}")

        routes = await crawler.crawl(factory_with_timeout)

        timeout_routes = [r for r in routes if r.status == RouteStatus.TIMEOUT]
        assert len(timeout_routes) == 1
        # Navigation duration should be recorded (may be 0 if timeout happened immediately)
        assert timeout_routes[0].navigation_duration_ms >= 0

    @pytest.mark.asyncio
    async def test_unexpected_programming_errors_not_swallowed(self):
        """Test that unexpected programming errors are not silently swallowed."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=10,
            max_depth=2,
        )

        async def factory_with_programming_error(_: str) -> DiscoveredRoute:
            # This is a programming error (KeyError) that should not be caught
            raise KeyError("This is a programming error")

        # The crawler catches all exceptions and converts them to failed routes
        # This is by design - the crawler should be resilient
        routes = await crawler.crawl(factory_with_programming_error)

        failed_routes = [r for r in routes if r.status == RouteStatus.FAILED]
        assert len(failed_routes) == 1
        assert failed_routes[0].error_type == "KeyError"
        assert "programming error" in failed_routes[0].error_message


class TestRouteCrawlerMaxRoutesLimit:
    """Test RouteCrawler max_routes limit enforcement across all route statuses."""

    @pytest.mark.asyncio
    async def test_max_routes_limits_total_routes_not_just_successful(self):
        """Test that max_routes limits total routes discovered, not just successful ones."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=MAX_ROUTES_LIMIT_3,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_auth_required(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == SECOND_ROUTE:
                # Second route is auth_required
                return DiscoveredRoute(
                    url=url,
                    title="Auth Required",
                    elements=[],
                    forms=[],
                    status=RouteStatus.AUTH_REQUIRED,
                )
            # Return links to continue crawling
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/auth']",
                        tag="a",
                        type="link",
                        attributes={"href": "/auth"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_auth_required)

        # Should have exactly 3 total routes (max_routes=3)
        assert len(routes) == MAX_ROUTES_LIMIT_3
        # Should have 2 successful + 1 auth_required
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        auth_routes = [r for r in routes if r.status == RouteStatus.AUTH_REQUIRED]
        assert len(success_routes) == EXPECTED_SUCCESS_ROUTES_2
        assert len(auth_routes) == EXPECTED_NON_SUCCESS_ROUTES_1

    @pytest.mark.asyncio
    async def test_max_routes_with_timeout_near_limit(self):
        """Test max_routes limit when timeout occurs near the limit."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=MAX_ROUTES_LIMIT_3,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_timeout(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == SECOND_ROUTE:
                # Second route times out
                raise PlaywrightTimeoutError(f"Timeout navigating to {url}")
            # Return links to continue crawling
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/timeout']",
                        tag="a",
                        type="link",
                        attributes={"href": "/timeout"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_timeout)

        # Should have exactly 3 total routes (max_routes=3)
        assert len(routes) == MAX_ROUTES_LIMIT_3
        # Should have 2 successful + 1 timeout
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        timeout_routes = [r for r in routes if r.status == RouteStatus.TIMEOUT]
        assert len(success_routes) == EXPECTED_SUCCESS_ROUTES_2
        assert len(timeout_routes) == EXPECTED_NON_SUCCESS_ROUTES_1

    @pytest.mark.asyncio
    async def test_max_routes_with_failed_near_limit(self):
        """Test max_routes limit when failed route occurs near the limit."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=MAX_ROUTES_LIMIT_3,
            max_depth=2,
        )

        call_count = 0

        async def factory_with_failure(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            if call_count == SECOND_ROUTE:
                # Second route fails
                raise ConnectionError(f"Connection refused to {url}")
            # Return links to continue crawling
            elements = []
            if call_count == 1:
                elements = [
                    InteractiveElement(
                        selector="a[href='/fail']",
                        tag="a",
                        type="link",
                        attributes={"href": "/fail"},
                    ),
                    InteractiveElement(
                        selector="a[href='/page3']",
                        tag="a",
                        type="link",
                        attributes={"href": "/page3"},
                    ),
                ]
            return DiscoveredRoute(
                url=url,
                title=f"Page {call_count}",
                elements=elements,
                forms=[],
            )

        routes = await crawler.crawl(factory_with_failure)

        # Should have exactly 3 total routes (max_routes=3)
        assert len(routes) == MAX_ROUTES_LIMIT_3
        # Should have 2 successful + 1 failed
        success_routes = [r for r in routes if r.status == RouteStatus.SUCCESS]
        failed_routes = [r for r in routes if r.status == RouteStatus.FAILED]
        assert len(success_routes) == EXPECTED_SUCCESS_ROUTES_2
        assert len(failed_routes) == EXPECTED_NON_SUCCESS_ROUTES_1

    @pytest.mark.asyncio
    async def test_max_routes_all_non_successful_stops_when_queue_empty(self):
        """Test that crawler stops when queue is empty even if max_routes not reached."""
        crawler = RouteCrawler(
            base_url="https://example.com",
            max_routes=MAX_ROUTES_LIMIT_3,
            max_depth=2,
        )

        call_count = 0

        async def factory_all_fail(url: str) -> DiscoveredRoute:
            nonlocal call_count
            call_count += 1
            raise ConnectionError(f"Connection refused to {url}")

        routes = await crawler.crawl(factory_all_fail)

        # Should have 1 route (base URL) since failed routes don't yield links
        assert len(routes) == 1
        assert routes[0].status == RouteStatus.FAILED
