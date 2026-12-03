"""Unit tests for URL utilities."""

from agentrx.utils.url import (
    extract_domain,
    is_allowed_domain,
    is_internal_link,
    is_same_domain,
    join_url,
    normalize_url,
    validate_url,
)


class TestValidateURL:
    """Test URL validation."""

    def test_valid_https_url(self):
        result = validate_url("https://example.com")
        assert result.is_valid is True
        assert result.normalized_url == "https://example.com/"

    def test_valid_http_url(self):
        result = validate_url("http://example.com")
        assert result.is_valid is True
        assert result.normalized_url == "http://example.com/"

    def test_valid_url_with_path(self):
        result = validate_url("https://example.com/path/to/page")
        assert result.is_valid is True
        assert result.normalized_url == "https://example.com/path/to/page"

    def test_valid_url_with_query(self):
        result = validate_url("https://example.com/path?query=value&other=123")
        assert result.is_valid is True
        assert "query=value" in result.normalized_url

    def test_invalid_empty_url(self):
        result = validate_url("")
        assert result.is_valid is False
        assert "empty" in result.error.lower()

    def test_invalid_no_scheme(self):
        result = validate_url("example.com")
        assert result.is_valid is False
        assert "http:// or https://" in result.error

    def test_invalid_no_domain(self):
        result = validate_url("https://")
        assert result.is_valid is False
        assert "domain" in result.error.lower()

    def test_invalid_whitespace_only(self):
        result = validate_url("   ")
        assert result.is_valid is False


class TestNormalizeURL:
    """Test URL normalization."""

    def test_normalize_lowercase_domain(self):
        assert normalize_url("https://EXAMPLE.COM") == "https://example.com/"

    def test_normalize_remove_fragment(self):
        assert normalize_url("https://example.com/page#section") == "https://example.com/page"

    def test_normalize_multiple_slashes(self):
        assert (
            normalize_url("https://example.com//path//to//page")
            == "https://example.com/path/to/page"
        )

    def test_normalize_preserves_query(self):
        url = "https://example.com/path?a=1&b=2"
        assert normalize_url(url) == url


class TestExtractDomain:
    """Test domain extraction."""

    def test_extract_simple_domain(self):
        assert extract_domain("https://example.com/path") == "example.com"

    def test_extract_subdomain(self):
        assert extract_domain("https://sub.example.com") == "sub.example.com"

    def test_extract_with_port(self):
        assert extract_domain("https://example.com:8080") == "example.com:8080"


class TestIsSameDomain:
    """Test same domain checking."""

    def test_same_domain_true(self):
        assert is_same_domain("https://example.com/page1", "https://example.com/page2") is True

    def test_same_domain_false(self):
        assert is_same_domain("https://example.com", "https://other.com") is False

    def test_subdomain_different(self):
        assert is_same_domain("https://example.com", "https://sub.example.com") is False


class TestIsAllowedDomain:
    """Test allowed domain checking."""

    def test_empty_allowed_allows_all(self):
        assert is_allowed_domain("https://example.com", []) is True
        assert is_allowed_domain("https://anything.com", []) is True

    def test_exact_match(self):
        assert is_allowed_domain("https://example.com", ["example.com"]) is True

    def test_subdomain_allowed(self):
        assert is_allowed_domain("https://sub.example.com", ["example.com"]) is True

    def test_not_allowed(self):
        assert is_allowed_domain("https://other.com", ["example.com"]) is False

    def test_case_insensitive(self):
        assert is_allowed_domain("https://EXAMPLE.COM", ["example.com"]) is True


class TestJoinURL:
    """Test URL joining."""

    def test_join_relative_path(self):
        result = join_url("https://example.com/base", "page.html")
        assert result == "https://example.com/page.html"

    def test_join_absolute_path(self):
        result = join_url("https://example.com/base/page", "/other.html")
        assert result == "https://example.com/other.html"

    def test_join_full_url(self):
        result = join_url("https://example.com/base", "https://other.com/page")
        assert result == "https://other.com/page"

    def test_join_javascript_returns_none(self):
        assert join_url("https://example.com", "javascript:alert(1)") is None

    def test_join_mailto_returns_none(self):
        assert join_url("https://example.com", "mailto:test@example.com") is None

    def test_join_anchor_returns_none(self):
        assert join_url("https://example.com", "#section") is None

    def test_join_empty_returns_none(self):
        assert join_url("https://example.com", "") is None


class TestIsInternalLink:
    """Test internal link checking."""

    def test_same_domain_internal(self):
        assert is_internal_link("https://example.com", "/page.html") is True

    def test_subdomain_with_allowed(self):
        assert (
            is_internal_link("https://example.com", "https://sub.example.com/page", ["example.com"])
            is True
        )

    def test_external_not_allowed(self):
        assert is_internal_link("https://example.com", "https://other.com/page") is False

    def test_javascript_not_internal(self):
        assert is_internal_link("https://example.com", "javascript:void(0)") is False
