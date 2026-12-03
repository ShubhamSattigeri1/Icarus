"""Page inspector for DOM element extraction."""

import contextlib
import re
import uuid
from typing import Any
from urllib.parse import urlparse

from playwright.async_api import Page as PlaywrightPage

from .models import (
    ConsoleError,
    FailedRequest,
    FormInfo,
    HeadingInfo,
    InputInfo,
    InteractiveElement,
    PageInspectionResult,
)

# HTTP status code ranges
HTTP_CLIENT_ERROR_MIN = 400
HTTP_SERVER_ERROR_MAX = 600

# Correlation time window (ms) - events within this window are considered related
CORRELATION_TIME_WINDOW_MS = 5000


class PageInspector:
    """Inspects a page for interactive elements, forms, and other data."""

    def __init__(self, page: PlaywrightPage):
        self.page = page
        self._console_errors: list[ConsoleError] = []
        self._failed_requests: list[FailedRequest] = []
        self._failed_request_urls: dict[str, list[FailedRequest]] = {}
        self._setup_listeners()

    def _setup_listeners(self) -> None:
        """Set up console and network listeners."""
        self.page.on("console", self._on_console)
        self.page.on("requestfailed", self._on_request_failed)
        self.page.on("response", self._on_response)

    def _on_console(self, msg: Any) -> None:
        """Handle console messages."""
        try:
            if msg.type in ("error", "warning"):
                # Extract location metadata
                location = msg.location
                url = None
                line_number = None
                column_number = None
                if location:
                    url = location.get("url")
                    line_number = location.get("lineNumber")
                    column_number = location.get("columnNumber")

                console_error = ConsoleError(
                    type=msg.type,
                    text=msg.text,
                    location=str(location) if location else None,
                    url=url,
                    line_number=line_number,
                    column_number=column_number,
                )
                # Try to correlate with failed requests
                self._correlate_console_error(console_error)
                self._console_errors.append(console_error)
        except Exception:
            # Isolate console callback errors to avoid disrupting crawling
            pass

    def _on_request_failed(self, request: Any) -> None:
        """Handle failed requests (transport-level failures)."""
        try:
            # request.failure is a RequestFailure object with error_text property
            # In older Playwright versions it might be a string
            failure = request.failure
            if failure is None:
                error_text = "Unknown error"
            elif hasattr(failure, "error_text"):
                error_text = failure.error_text
            else:
                error_text = str(failure)

            # Try to get resource type
            resource_type = None
            if hasattr(request, "resource_type"):
                resource_type = request.resource_type

            failed_request = FailedRequest(
                url=request.url,
                method=request.method,
                status=None,  # No HTTP response for transport failures
                error=error_text,
                error_type="transport",
                resource_type=resource_type,
            )
            self._track_failed_request(failed_request)
            self._failed_requests.append(failed_request)
        except Exception:
            # Isolate callback errors to avoid disrupting crawling
            pass

    def _on_response(self, response: Any) -> None:
        """Handle HTTP responses to capture error status codes."""
        try:
            status = response.status
            if HTTP_CLIENT_ERROR_MIN <= status < HTTP_SERVER_ERROR_MAX:
                # HTTP error response (4xx, 5xx)
                # Extract response headers
                response_headers = None
                with contextlib.suppress(Exception):
                    response_headers = dict(response.headers)

                # Try to get resource type
                resource_type = None
                if hasattr(response.request, "resource_type"):
                    resource_type = response.request.resource_type

                failed_request = FailedRequest(
                    url=response.url,
                    method=response.request.method,
                    status=status,
                    error=f"HTTP {status}",
                    error_type="http_error",
                    resource_type=resource_type,
                    response_headers=response_headers,
                )
                self._track_failed_request(failed_request)
                self._failed_requests.append(failed_request)
        except Exception:
            # Isolate callback errors to avoid disrupting crawling
            pass

    def _track_failed_request(self, failed_request: FailedRequest) -> None:
        """Track failed request by URL for correlation."""
        url = failed_request.url
        if url not in self._failed_request_urls:
            self._failed_request_urls[url] = []
        self._failed_request_urls[url].append(failed_request)

    def _normalize_url_for_correlation(self, url: str) -> str:
        """Normalize URL for correlation comparison."""
        try:
            parsed = urlparse(url)
            # Remove fragment and normalize
            normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            if parsed.query:
                normalized += f"?{parsed.query}"
            return normalized.rstrip("/")
        except Exception:
            return url.rstrip("/")

    def _correlate_console_error(self, console_error: ConsoleError) -> None:
        """Correlate console error with failed requests using multiple strategies."""
        # Strategy 1: Direct URL from console error metadata
        candidate_urls: list[str] = []
        if console_error.url:
            candidate_urls.append(console_error.url)

        # Strategy 2: Extract URL from console error text
        url_match = re.search(r'https?://[^\s\'"\)]+', console_error.text)
        if url_match:
            candidate_urls.append(url_match.group(0))

        if not candidate_urls:
            return

        # Normalize candidate URLs
        normalized_candidates = [self._normalize_url_for_correlation(u) for u in candidate_urls]

        # Find matching failed requests using normalized URL comparison
        for url, requests in self._failed_request_urls.items():
            normalized_failed_url = self._normalize_url_for_correlation(url)
            for candidate in normalized_candidates:
                if (
                    normalized_failed_url == candidate
                    or normalized_failed_url.startswith(candidate)
                    or candidate.startswith(normalized_failed_url)
                ):
                    # Check time proximity if timestamps are available
                    for req in requests:
                        if req.correlation_id is None:
                            # Check time window (if both have timestamps)
                            if console_error.timestamp and req.timestamp:
                                time_diff = abs(
                                    (console_error.timestamp - req.timestamp).total_seconds()
                                    * 1000,
                                )
                                if time_diff > CORRELATION_TIME_WINDOW_MS:
                                    continue
                            # Generate correlation ID
                            correlation_id = str(uuid.uuid4())[:8]
                            console_error.correlation_id = correlation_id
                            req.correlation_id = correlation_id
                            return

    async def inspect(self) -> PageInspectionResult:
        """Perform full page inspection."""
        title = await self.page.title()

        elements = await self._extract_elements()
        forms = await self._extract_forms()
        headings = await self._extract_headings()

        return PageInspectionResult(
            url=self.page.url,
            title=title,
            elements=elements,
            forms=forms,
            headings=headings,
            console_errors=self._console_errors.copy(),
            failed_requests=self._failed_requests.copy(),
        )

    async def _extract_elements(self) -> list[InteractiveElement]:
        """Extract interactive elements from the page using batched evaluation."""
        elements = []

        # Single batched evaluation to extract all interactive elements
        try:
            raw_elements = await self.page.evaluate("""() => {
                const selectors = {
                    button: "button, [role='button'], input[type='button'], input[type='submit'], input[type='reset']",
                    link: "a[href]",
                    input: "input:not([type='hidden']), textarea, select",
                    checkbox: "input[type='checkbox']",
                    radio: "input[type='radio']",
                    file: "input[type='file']",
                };

                const results = [];

                for (const [elemType, selector] of Object.entries(selectors)) {
                    try {
                        const elements = document.querySelectorAll(selector);
                        for (const el of elements) {
                            // Skip if already processed (some elements match multiple selectors)
                            const tag = el.tagName.toLowerCase();
                            const isInput = tag === 'input' || tag === 'textarea' || tag === 'select';
                            const type = el.getAttribute('type') || '';

                            // Determine element type more precisely
                            let detectedType = elemType;
                            if (elemType === 'button' && (tag === 'input' || tag === 'button')) {
                                if (type === 'checkbox') detectedType = 'checkbox';
                                else if (type === 'radio') detectedType = 'radio';
                                else if (type === 'file') detectedType = 'file';
                                else if (type === 'submit' || type === 'button' || type === 'reset') detectedType = 'button';
                            } else if (elemType === 'input' && isInput) {
                                if (type === 'checkbox') detectedType = 'checkbox';
                                else if (type === 'radio') detectedType = 'radio';
                                else if (type === 'file') detectedType = 'file';
                            }

                            // Get text content
                            let text = el.textContent?.trim() || null;
                            if (!text && isInput) {
                                text = el.getAttribute('placeholder') || null;
                            }

                            // Build selector
                            let cssSelector = 'unknown';
                            let current = el;
                            if (el.id) {
                                cssSelector = '#' + el.id;
                            } else if (el.name) {
                                cssSelector = '[name="' + el.name + '"]';
                            } else {
                                let path = [];
                                while (current && current.nodeType === Node.ELEMENT_NODE) {
                                    let sel = current.tagName.toLowerCase();
                                    if (current.className) {
                                        sel += '.' + Array.from(current.classList).join('.');
                                    }
                                    path.unshift(sel);
                                    current = current.parentElement;
                                }
                                cssSelector = path.join(' > ');
                            }

                            // Get all relevant attributes
                            const attrs: Record<string, string> = {};
                            const attrNames = ['id', 'name', 'class', 'href', 'type', 'placeholder', 'value', 'role', 'aria-label'];
                            for (const attr of attrNames) {
                                const val = current?.getAttribute?.(attr) || el.getAttribute(attr);
                                if (val) attrs[attr] = val;
                            }

                            results.push({
                                selector: cssSelector,
                                tag: tag,
                                type: detectedType,
                                text: text,
                                attributes: attrs,
                            });
                        }
                    } catch (e) {
                        // Continue on selector errors
                    }
                }

                return results;
            }""")

            # Convert raw results to InteractiveElement objects
            for raw in raw_elements:
                try:
                    elements.append(
                        InteractiveElement(
                            selector=raw.get("selector", "unknown"),
                            tag=raw.get("tag", "unknown"),
                            type=raw.get("type", "unknown"),
                            text=raw.get("text"),
                            attributes=raw.get("attributes", {}),
                        ),
                    )
                except Exception:
                    continue

        except Exception:
            # Fallback to original method if batched evaluation fails
            elements = await self._extract_elements_fallback()

        return elements

    async def _extract_elements_fallback(self) -> list[InteractiveElement]:
        """Fallback to original element extraction method."""
        elements = []

        selectors = {
            "button": "button, [role='button'], input[type='button'], input[type='submit'], input[type='reset']",
            "link": "a[href]",
            "input": "input:not([type='hidden']), textarea, select",
            "checkbox": "input[type='checkbox']",
            "radio": "input[type='radio']",
            "file": "input[type='file']",
        }

        for elem_type, selector in selectors.items():
            try:
                locators = await self.page.locator(selector).all()
                for locator in locators:
                    element = await self._create_element(locator, elem_type)
                    if element:
                        elements.append(element)
            except Exception:
                continue

        return elements

    async def _create_element(self, locator: Any, elem_type: str) -> InteractiveElement | None:
        """Create an InteractiveElement from a locator."""
        try:
            tag = await locator.evaluate("el => el.tagName.toLowerCase()")
            text = await locator.text_content()
            text = text.strip() if text else None

            if not text and tag in ("input", "textarea"):
                text = await locator.get_attribute("placeholder")

            selector = await self._get_unique_selector(locator)
            attributes = await self._get_attributes(locator)

            return InteractiveElement(
                selector=selector,
                tag=tag,
                type=elem_type,
                text=text,
                attributes=attributes,
            )
        except Exception:
            return None

    async def _get_unique_selector(self, locator: Any) -> str:
        """Generate a unique CSS selector for an element."""
        try:
            result = await locator.evaluate("""el => {
                if (el.id) return '#' + el.id;
                if (el.name) return '[name="' + el.name + '"]';
                let path = [];
                while (el && el.nodeType === Node.ELEMENT_NODE) {
                    let selector = el.tagName.toLowerCase();
                    if (el.className) {
                        selector += '.' + Array.from(el.classList).join('.');
                    }
                    path.unshift(selector);
                    el = el.parentElement;
                }
                return path.join(' > ');
            }""")
            return str(result)
        except Exception:
            return "unknown"

    async def _get_attributes(self, locator: Any) -> dict[str, str]:
        """Get relevant attributes from an element."""
        attrs: dict[str, str] = {}
        for attr in [
            "id",
            "name",
            "class",
            "href",
            "type",
            "placeholder",
            "value",
            "role",
            "aria-label",
        ]:
            try:
                value = await locator.get_attribute(attr)
                if value:
                    attrs[attr] = value
            except Exception:
                pass
        return attrs

    async def _extract_forms(self) -> list[FormInfo]:
        """Extract forms from the page using batched evaluation."""
        forms = []

        try:
            raw_forms = await self.page.evaluate("""() => {
                const forms = document.querySelectorAll('form');
                const results = [];

                for (const form of forms) {
                    // Build selector for form
                    let cssSelector = 'unknown';
                    if (form.id) {
                        cssSelector = '#' + form.id;
                    } else if (form.name) {
                        cssSelector = '[name="' + form.name + '"]';
                    } else {
                        let path = [];
                        let current = form;
                        while (current && current.nodeType === Node.ELEMENT_NODE) {
                            let sel = current.tagName.toLowerCase();
                            if (current.className) {
                                sel += '.' + Array.from(current.classList).join('.');
                            }
                            path.unshift(sel);
                            current = current.parentElement;
                        }
                        cssSelector = path.join(' > ');
                    }

                    const action = form.getAttribute('action') || '';
                    const method = (form.getAttribute('method') || 'GET').toUpperCase();

                    // Extract inputs
                    const inputs = [];
                    const inputElements = form.querySelectorAll('input, textarea, select');
                    for (const input of inputElements) {
                        let inputSelector = 'unknown';
                        if (input.id) {
                            inputSelector = '#' + input.id;
                        } else if (input.name) {
                            inputSelector = '[name="' + input.name + '"]';
                        } else {
                            let path = [];
                            let current = input;
                            while (current && current.nodeType === Node.ELEMENT_NODE) {
                                let sel = current.tagName.toLowerCase();
                                if (current.className) {
                                    sel += '.' + Array.from(current.classList).join('.');
                                }
                                path.unshift(sel);
                                current = current.parentElement;
                            }
                            inputSelector = path.join(' > ');
                        }

                        const name = input.getAttribute('name');
                        const type = input.getAttribute('type') || 'text';
                        const required = input.hasAttribute('required');
                        const placeholder = input.getAttribute('placeholder');
                        const value = input.getAttribute('value');

                        inputs.push({
                            selector: inputSelector,
                            name: name,
                            type: type,
                            required: required,
                            placeholder: placeholder,
                            value: value,
                        });
                    }

                    results.push({
                        selector: cssSelector,
                        action: action,
                        method: method,
                        inputs: inputs,
                    });
                }

                return results;
            }""")

            for raw in raw_forms:
                try:
                    inputs = [
                        InputInfo(
                            selector=raw_input.get("selector", "unknown"),
                            name=raw_input.get("name"),
                            type=raw_input.get("type", "text"),
                            required=raw_input.get("required", False),
                            placeholder=raw_input.get("placeholder"),
                            value=raw_input.get("value"),
                        )
                        for raw_input in raw.get("inputs", [])
                    ]

                    forms.append(
                        FormInfo(
                            selector=raw.get("selector", "unknown"),
                            action=raw.get("action") or None,
                            method=raw.get("method", "GET"),
                            inputs=inputs,
                        ),
                    )
                except Exception:
                    continue

        except Exception:
            # Fallback to original method
            forms = await self._extract_forms_fallback()

        return forms

    async def _extract_forms_fallback(self) -> list[FormInfo]:
        """Fallback to original form extraction method."""
        forms = []

        try:
            form_locators = await self.page.locator("form").all()
            for form_locator in form_locators:
                form = await self._create_form(form_locator)
                if form:
                    forms.append(form)
        except Exception:
            pass

        return forms

    async def _create_form(self, locator: Any) -> FormInfo | None:
        """Create a FormInfo from a form locator."""
        try:
            selector = await self._get_unique_selector(locator)
            action = await locator.get_attribute("action")
            method = (await locator.get_attribute("method") or "GET").upper()

            inputs = []
            input_locators = await locator.locator("input, textarea, select").all()
            for input_locator in input_locators:
                input_info = await self._create_input(input_locator)
                if input_info:
                    inputs.append(input_info)

            return FormInfo(
                selector=selector,
                action=action,
                method=method,
                inputs=inputs,
            )
        except Exception:
            return None

    async def _create_input(self, locator: Any) -> InputInfo | None:
        """Create an InputInfo from an input locator."""
        try:
            selector = await self._get_unique_selector(locator)
            name = await locator.get_attribute("name")
            input_type = await locator.get_attribute("type") or "text"
            required = await locator.get_attribute("required") is not None
            placeholder = await locator.get_attribute("placeholder")
            value = await locator.get_attribute("value")

            return InputInfo(
                selector=selector,
                name=name,
                type=input_type,
                required=required,
                placeholder=placeholder,
                value=value,
            )
        except Exception:
            return None

    async def _extract_headings(self) -> list[HeadingInfo]:
        """Extract headings from the page using batched evaluation."""
        headings = []

        try:
            raw_headings = await self.page.evaluate("""() => {
                const results = [];

                for (let level = 1; level <= 6; level++) {
                    const elements = document.querySelectorAll('h' + level);
                    for (const el of elements) {
                        const text = el.textContent?.trim();
                        if (!text) continue;

                        let cssSelector = 'unknown';
                        if (el.id) {
                            cssSelector = '#' + el.id;
                        } else {
                            let path = [];
                            let current = el;
                            while (current && current.nodeType === Node.ELEMENT_NODE) {
                                let sel = current.tagName.toLowerCase();
                                if (current.className) {
                                    sel += '.' + Array.from(current.classList).join('.');
                                }
                                path.unshift(sel);
                                current = current.parentElement;
                            }
                            cssSelector = path.join(' > ');
                        }

                        results.push({
                            level: level,
                            text: text,
                            selector: cssSelector,
                        });
                    }
                }

                return results;
            }""")

            for raw in raw_headings:
                try:
                    headings.append(
                        HeadingInfo(
                            level=raw.get("level", 1),
                            text=raw.get("text", ""),
                            selector=raw.get("selector", "unknown"),
                        ),
                    )
                except Exception:
                    continue

        except Exception:
            # Fallback to original method
            headings = await self._extract_headings_fallback()

        return headings

    async def _extract_headings_fallback(self) -> list[HeadingInfo]:
        """Fallback to original heading extraction method."""
        headings = []

        for level in range(1, 7):
            try:
                locators = await self.page.locator(f"h{level}").all()
                for locator in locators:
                    text = await locator.text_content()
                    if text:
                        text = text.strip()
                        selector = await self._get_unique_selector(locator)
                        headings.append(
                            HeadingInfo(
                                level=level,
                                text=text,
                                selector=selector,
                            ),
                        )
            except Exception:
                continue

        return headings

    def get_console_errors(self) -> list[ConsoleError]:
        """Get collected console errors."""
        return self._console_errors.copy()

    def get_failed_requests(self) -> list[FailedRequest]:
        """Get collected failed requests."""
        return self._failed_requests.copy()
