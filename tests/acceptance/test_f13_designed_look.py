"""Change PRD 002, feature 1: designed look and page frame (tokens, fonts, nav, focus)."""

import re
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import pytest

from tests.acceptance.helpers import page

DESIGN_TOKENS = Path(__file__).resolve().parents[2] / "factory" / "design" / "tokens.css"
FONT_FILES = {
    "inter-latin-400-normal.woff2",
    "inter-latin-600-normal.woff2",
    "bricolage-grotesque-latin-600-normal.woff2",
    "bricolage-grotesque-latin-700-normal.woff2",
    "ibm-plex-mono-latin-500-normal.woff2",
}
_STYLESHEET = re.compile(r'<link[^>]+href="(/static/[^"?]+\.css)', re.IGNORECASE)
_FONT_URL = re.compile(r"url\(\s*['\"]?([^)'\"]+)['\"]?\s*\)")


def _stylesheet_paths(html: str) -> list[str]:
    return _STYLESHEET.findall(html)


def _all_css(client: Any) -> str:
    paths = _stylesheet_paths(client.get("/").text)
    assert paths, "the page links no stylesheet"
    return "\n".join(client.get(path).text for path in paths)


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_stylesheet_defines_the_design_tokens_with_dark_values(logged_in_client):
    """PRD change F1: GET / includes a stylesheet that defines --basil: #2d7a4e and
    --saffron: #e8a91f on :root, with dark values under prefers-color-scheme: dark."""
    css = _all_css(logged_in_client)

    assert re.search(r"--basil:\s*#2d7a4e", css, re.IGNORECASE)
    assert re.search(r"--saffron:\s*#e8a91f", css, re.IGNORECASE)
    assert ":root" in css
    assert re.search(r"prefers-color-scheme:\s*dark", css)


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_served_tokens_are_the_design_tokens(logged_in_client):
    """ADR-009: /static/tokens.css is a verbatim copy of factory/design/tokens.css."""
    served = logged_in_client.get("/static/tokens.css")

    assert served.status_code == 200
    assert served.text == DESIGN_TOKENS.read_text()


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_fonts_are_served_by_the_app(logged_in_client):
    """PRD change F1: the page's fonts are served by the app itself (/static/fonts/*.woff2);
    all five vendored files declared in fonts.css resolve to real woff2 files."""
    declared = _FONT_URL.findall(logged_in_client.get("/static/fonts.css").text)

    urls = {urljoin("/static/fonts.css", url) for url in declared}
    assert {url.rsplit("/", 1)[-1] for url in urls} == FONT_FILES
    for url in urls:
        assert url.startswith("/static/fonts/")
        response = logged_in_client.get(url)
        assert response.status_code == 200, url
        assert response.content[:4] == b"wOF2", url


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_no_response_references_google_fonts(client, logged_in_client):
    """PRD change F1: no response references fonts.googleapis.com or fonts.gstatic.com
    (checked on the setup page, the plan page, settings and every stylesheet)."""
    responses = [client.get("/"), logged_in_client.get("/"), logged_in_client.get("/settings")]
    for path in _stylesheet_paths(responses[1].text):
        responses.append(logged_in_client.get(path))

    for response in responses:
        assert "fonts.googleapis.com" not in response.text
        assert "fonts.gstatic.com" not in response.text


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_pico_css_is_gone(logged_in_client):
    """ADR-009: Pico.css is removed; no page links it and it is no longer served."""
    html = logged_in_client.get("/").text

    assert "pico" not in html.lower()
    assert logged_in_client.get("/static/pico.classless.min.css").status_code == 404


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_nav_shows_brand_plan_settings_and_log_out_in_order(logged_in_client):
    """PRD change F1: the nav shows "Mealie Manager", then Plan and Settings, then Log out."""
    doc = page(logged_in_client.get("/"))

    nav = doc.one("nav").text
    assert nav.index("Mealie Manager") < nav.index("Plan") < nav.index("Settings")
    assert nav.index("Settings") < nav.index("Log out")
    assert doc.text("nav-plan") == "Plan"
    assert doc.text("nav-settings") == "Settings"
    assert doc.text("nav-logout") == "Log out"


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_settings_link_is_the_current_page_on_settings(logged_in_client):
    """PRD change F1: on /settings the Settings link has aria-current="page", and Plan does
    not."""
    doc = page(logged_in_client.get("/settings"))

    assert doc.one("nav-settings").attrs.get("aria-current") == "page"
    assert "aria-current" not in doc.one("nav-plan").attrs


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_plan_link_is_the_current_page_on_the_plan_form(logged_in_client):
    """PRD change F1 (converse): on / the Plan link is current and Settings is not."""
    doc = page(logged_in_client.get("/"))

    assert doc.one("nav-plan").attrs.get("aria-current") == "page"
    assert "aria-current" not in doc.one("nav-settings").attrs


@pytest.mark.skip(reason="pending: F13 designed look and page frame")
def test_f13_keyboard_focus_gets_a_two_pixel_outline(logged_in_client):
    """PRD change F1: every focusable element gets a visible 2px outline when focused with
    the keyboard (a :focus-visible rule; the browser test checks it on a live element)."""
    css = _all_css(logged_in_client)

    rule = re.search(r":focus-visible[^{]*\{([^}]*)\}", css)
    assert rule is not None, "no :focus-visible rule"
    assert re.search(r"outline:\s*2px\s+solid", rule.group(1))
