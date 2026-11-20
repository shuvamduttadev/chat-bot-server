from app.services.domain_validation import is_origin_allowed


def test_exact_host_matching_is_case_insensitive():
    assert is_origin_allowed("https://Example.COM:8443", ["example.com"], "production")
    assert not is_origin_allowed("https://sub.example.com", ["example.com"], "production")


def test_wildcard_matches_subdomains_but_not_bare_domain():
    assert is_origin_allowed("https://shop.example.com", ["*.example.com"], "production")
    assert not is_origin_allowed("https://example.com", ["*.example.com"], "production")


def test_configured_scheme_and_port_are_ignored():
    assert is_origin_allowed("https://customer-site.com/path", ["https://customer-site.com:3000"], "production")


def test_development_localhost_defaults():
    assert is_origin_allowed("http://localhost:3000", [], "development")
    assert is_origin_allowed("http://127.0.0.1:3000", [], "development")


def test_empty_list_and_missing_origin_by_environment():
    assert is_origin_allowed(None, [], "development")
    assert not is_origin_allowed(None, [], "production")
    assert is_origin_allowed(None, ["example.com"], "development")
    assert not is_origin_allowed(None, ["example.com"], "production")
