"""URL validation, normalization, and domain utilities."""

import re
from dataclasses import dataclass
from urllib.parse import urldefrag, urljoin, urlparse


@dataclass(frozen=True)
class URLValidationResult:
    """Result of URL validation."""

    is_valid: bool
    normalized_url: str | None = None
    error: str | None = None


def validate_url(url: str) -> URLValidationResult:
    """
    Validate and normalize a URL.

    Args:
        url: The URL to validate

    Returns:
        URLValidationResult with validation status and normalized URL
    """
    if not url or not isinstance(url, str):
        return URLValidationResult(is_valid=False, error="URL cannot be empty")

    url = url.strip()

    if not url:
        return URLValidationResult(is_valid=False, error="URL cannot be empty")

    if not (url.startswith(("http://", "https://"))):
        return URLValidationResult(
            is_valid=False,
            error="URL must start with http:// or https://",
            normalized_url=None,
        )

    try:
        parsed = urlparse(url)
        if not parsed.netloc:
            return URLValidationResult(is_valid=False, error="URL must have a valid domain")

        normalized = normalize_url(url)
        return URLValidationResult(is_valid=True, normalized_url=normalized)
    except Exception as e:
        return URLValidationResult(is_valid=False, error=f"Invalid URL format: {e}")


def normalize_url(url: str) -> str:
    """
    Normalize a URL by removing fragments and ensuring consistent format.

    Args:
        url: The URL to normalize

    Returns:
        Normalized URL string
    """
    url = url.strip()
    url, _ = urldefrag(url)
    parsed = urlparse(url)
    return parsed._replace(
        scheme=parsed.scheme.lower(),
        netloc=parsed.netloc.lower(),
        path=re.sub(r"/+", "/", parsed.path) or "/",
    ).geturl()


def extract_domain(url: str) -> str:
    """
    Extract the domain (netloc) from a URL.

    Args:
        url: The URL to extract domain from

    Returns:
        Domain string (e.g., "example.com")
    """
    parsed = urlparse(url)
    return parsed.netloc.lower()


def is_same_domain(url1: str, url2: str) -> bool:
    """
    Check if two URLs belong to the same domain.

    Args:
        url1: First URL
        url2: Second URL

    Returns:
        True if same domain, False otherwise
    """
    return extract_domain(url1) == extract_domain(url2)


def is_allowed_domain(url: str, allowed_domains: list[str]) -> bool:
    """
    Check if a URL's domain is in the allowed domains list.

    Args:
        url: The URL to check
        allowed_domains: List of allowed domains (empty = allow all)

    Returns:
        True if allowed, False otherwise
    """
    if not allowed_domains:
        return True

    domain = extract_domain(url)
    return any(
        domain == allowed.lower() or domain.endswith(f".{allowed.lower()}")
        for allowed in allowed_domains
    )


def join_url(base: str, href: str) -> str | None:
    """
    Join a base URL with a relative or absolute href.

    Args:
        base: Base URL
        href: Relative or absolute href

    Returns:
        Absolute URL or None if invalid
    """
    if not href or not isinstance(href, str):
        return None

    href = href.strip()
    if not href:
        return None

    if href.startswith(("javascript:", "mailto:", "tel:", "#")):
        return None

    try:
        absolute = urljoin(base, href)
        result = validate_url(absolute)
        if result.is_valid:
            return result.normalized_url
    except Exception:
        pass
    return None


def is_internal_link(base_url: str, href: str, allowed_domains: list[str] | None = None) -> bool:
    """
    Check if a link is internal (same domain or allowed domain).

    Args:
        base_url: The base URL of the page
        href: The href attribute value
        allowed_domains: Optional list of allowed domains

    Returns:
        True if internal/allowed, False otherwise
    """
    absolute = join_url(base_url, href)
    if not absolute:
        return False

    if is_same_domain(base_url, absolute):
        return True

    if allowed_domains:
        return is_allowed_domain(absolute, allowed_domains)

    return False
