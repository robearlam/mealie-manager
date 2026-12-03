import ast
import sys
from pathlib import Path

import pytest

from mealie_manager.domain import domains
from mealie_manager.domain.domains import (
    domain_matches,
    list_site,
    normalise_domain,
    normalise_url,
    url_host,
)


def test_normalise_url_pinned_example() -> None:
    assert (
        normalise_url("HTTPS://WWW.Example.com/a/?utm_source=x&id=2#top")
        == "https://www.example.com/a?id=2"
    )


@pytest.mark.parametrize("param", ["utm_source=x", "UTM_Medium=y", "fbclid=z", "gclid=q"])
def test_normalise_url_drops_tracking_params(param: str) -> None:
    assert normalise_url(f"https://example.com/a?{param}&id=2") == "https://example.com/a?id=2"


def test_normalise_url_only_tracking_leaves_no_question_mark() -> None:
    assert normalise_url("https://example.com/a?utm_source=x&gclid=1") == "https://example.com/a"


def test_normalise_url_keeps_param_order() -> None:
    assert normalise_url("https://example.com/a?z=1&a=2&m=3") == "https://example.com/a?z=1&a=2&m=3"


def test_normalise_url_drops_fragment() -> None:
    assert normalise_url("https://example.com/a#section") == "https://example.com/a"


def test_normalise_url_keeps_www_and_port() -> None:
    assert normalise_url("http://www.Example.com:8080/x") == "http://www.example.com:8080/x"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("https://example.com/a/", "https://example.com/a"),
        ("https://example.com/", "https://example.com"),
        ("https://example.com", "https://example.com"),
    ],
)
def test_normalise_url_trailing_slash(raw: str, expected: str) -> None:
    assert normalise_url(raw) == expected


@pytest.mark.parametrize(
    "raw", ["mailto:a@b.com", "ftp://x.com/a", "example.com/a", "", "   ", "http://"]
)
def test_normalise_url_rejects_non_http(raw: str) -> None:
    assert normalise_url(raw) is None


@pytest.mark.parametrize(
    "raw",
    [
        "HTTPS://WWW.Example.com/a/?utm_source=x&id=2#top",
        "http://example.com:81/",
        "https://example.com/a?b=1&c=2",
    ],
)
def test_normalise_url_is_idempotent(raw: str) -> None:
    once = normalise_url(raw)
    assert once is not None
    assert normalise_url(once) == once


def test_normalise_domain_lowercases_and_strips_www() -> None:
    assert normalise_domain("WWW.BBCGoodFood.com") == "bbcgoodfood.com"
    assert normalise_domain("  m.bbcgoodfood.com ") == "m.bbcgoodfood.com"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "  ",
        "https://x.com",
        "x.com/path",
        "x.com:8080",
        "a@b.com",
        "two words.com",
        "localhost",
        "a..com",
        ".com",
        "x.com.",
        "www.",
        "x.com?q=1",
        "x.com#a",
    ],
)
def test_normalise_domain_rejects(raw: str) -> None:
    assert normalise_domain(raw) is None


@pytest.mark.parametrize("host", ["bbcgoodfood.com", "www.bbcgoodfood.com", "m.bbcgoodfood.com"])
def test_domain_matches_entry_and_subdomains(host: str) -> None:
    assert domain_matches("bbcgoodfood.com", host)


def test_domain_matches_deep_subdomain() -> None:
    assert domain_matches("bbcgoodfood.com", "a.b.bbcgoodfood.com")


@pytest.mark.parametrize("host", ["notbbcgoodfood.com", "bbcgoodfood.com.evil.net", "com"])
def test_domain_matches_rejects_lookalikes(host: str) -> None:
    assert not domain_matches("bbcgoodfood.com", host)


def test_domain_matches_empty_entry_and_longer_entry() -> None:
    assert not domain_matches("", "example.com")
    assert not domain_matches("www.example.com", "example.com")


def test_url_host() -> None:
    assert url_host("HTTPS://WWW.Example.com:8080/a") == "www.example.com"
    assert url_host("mailto:a@b.com") is None
    assert url_host("example.com") is None


@pytest.mark.parametrize(
    ("url", "site"),
    [
        ("https://www.AllRecipes.com/recipe/1", "allrecipes.com"),
        ("http://example.com:8080/a", "example.com"),
        ("https://m.example.com/a", "m.example.com"),
        ("http://localhost:9000/a", None),
        ("https://my_host.example.com/a", None),
        ("ftp://example.com/a", None),
        ("", None),
    ],
)
def test_list_site(url: str, site: str | None) -> None:
    assert list_site(url) == site


def test_domains_module_imports_only_stdlib() -> None:
    tree = ast.parse(Path(domains.__file__ or "").read_text())
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
    assert roots
    assert roots <= set(sys.stdlib_module_names)
