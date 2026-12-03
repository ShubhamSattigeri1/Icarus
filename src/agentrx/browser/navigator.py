"""URL navigation and validation."""

from dataclasses import dataclass
from urllib.parse import urlparse

from agentrx.utils.url import is_allowed_domain, join_url, normalize_url, validate_url


@dataclass
class ValidationResult:
    """Result of URL validation."""

    is_valid: bool
    normalized_url: str | None = None
    error: str | None = None


class Navigator:
    """Handles URL validation, normalization, and domain restriction."""

    def __init__(self, allowed_domains: list[str] | None = None):
        self.allowed_domains = [d.lower() for d in (allowed_domains or [])]

    def validate_url(self, url: str) -> ValidationResult:
        """Validate and normalize a URL."""
        result = validate_url(url)
        if not result.is_valid:
            return ValidationResult(is_valid=False, error=result.error)

        normalized = result.normalized_url
        if normalized is None:
            return ValidationResult(is_valid=False, error="Normalized URL is None")

        if not self.is_allowed_domain(normalized):
            return ValidationResult(
                is_valid=False,
                error=f"Domain not in allowed list: {self.allowed_domains}",
            )

        return ValidationResult(is_valid=True, normalized_url=normalized)

    def normalize_url(self, url: str) -> str:
        """Normalize a URL."""
        return normalize_url(url)

    def is_allowed_domain(self, url: str) -> bool:
        """Check if a URL's domain is allowed."""
        if not self.allowed_domains:
            return True
        return is_allowed_domain(url, self.allowed_domains)

    def join_url(self, base: str, href: str) -> str | None:
        """Join a base URL with a relative href."""
        return join_url(base, href)

    def get_domain(self, url: str) -> str:
        """Extract domain from URL."""
        return urlparse(url).netloc.lower()
