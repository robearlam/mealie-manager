import json
import re
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.acceptance.helpers import Page, page

APP_CSS = (
    Path(__file__).resolve().parents[2] / "src" / "mealie_manager" / "web" / "static" / "app.css"
)


def test_base_template_has_nav(app: FastAPI) -> None:
    html = app.state.templates.get_template("base.html").render()
    doc = Page(html)
    links = {e.attrs["href"]: e.text for e in doc.elements if e.tag == "a"}
    assert links == {"/": "Plan", "/settings": "Settings"}
    forms = [e for e in doc.elements if e.tag == "form"]
    assert len(forms) == 1
    assert forms[0].attrs["method"] == "post"
    assert forms[0].attrs["action"] == "/logout"
    assert "Log out" in doc.text("nav-logout")
    assert "/static/htmx.min.js" in html


def test_htmx_swaps_422_validation_responses(app: FastAPI) -> None:
    html = app.state.templates.get_template("base.html").render()
    metas = Page(html).named("meta", "htmx-config")
    assert len(metas) == 1
    config = json.loads(metas[0].get("content"))
    rules = {rule["code"]: rule for rule in config["responseHandling"]}
    assert rules["422"]["swap"] is True
    # 422 must be matched before the generic 4xx rule.
    codes = [rule["code"] for rule in config["responseHandling"]]
    assert codes.index("422") < codes.index("[45]..")


def test_htmx_is_served(client: TestClient) -> None:
    response = client.get("/static/htmx.min.js")
    assert response.status_code == 200
    assert "htmx 2.0.4" in response.text[:200]
    assert len(response.text) > 10_000


def test_app_css_is_served(client: TestClient) -> None:
    assert client.get("/static/app.css").status_code == 200


def test_base_links_tokens_fonts_then_app_css(app: FastAPI) -> None:
    """ADR-009: tokens, fonts and app styles in that order, all local, no Pico."""
    html = app.state.templates.get_template("base.html").render()
    assert (
        html.index("/static/tokens.css")
        < html.index("/static/fonts.css")
        < html.index("/static/app.css")
    )
    assert "pico" not in html.lower()
    assert "https://" not in "".join(line for line in html.splitlines() if "stylesheet" in line)


def test_every_font_url_in_fonts_css_resolves_to_a_font(client: TestClient) -> None:
    css = client.get("/static/fonts.css").text
    urls = re.findall(r'url\("([^"]+)"\)', css)
    assert len(urls) == 5
    assert css.count("font-display: swap") == 5
    for url in urls:
        response = client.get(url)
        assert response.status_code == 200, url
        assert (
            "font" in response.headers["content-type"]
            or "octet" in response.headers["content-type"]
        ), url


def test_app_css_uses_tokens_and_one_focus_rule() -> None:
    css = APP_CSS.read_text()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", css)
    assert not re.search(r"\b(rgb|rgba|hsl|hsla)\(", css)
    assert "--pico" not in css
    assert "prefers-color-scheme" not in css
    assert css.count(":focus-visible") == 1
    assert css.count("outline") == css.count("outline:") + css.count("outline-offset:")


def test_settings_is_current_on_settings_sub_pages(logged_in_client: TestClient) -> None:
    good = {"no_repeat_days": "21", "suggestion_count": "5", "staples": "rice"}
    bad = good | {"no_repeat_days": "999"}
    for data, status in ((good, 200), (bad, 422)):
        response = logged_in_client.post("/settings/planning", data=data)
        assert response.status_code == status
        doc = page(response)
        assert doc.one("nav-settings").attrs.get("aria-current") == "page"
        assert "aria-current" not in doc.one("nav-plan").attrs


def test_login_and_setup_pages_use_the_auth_card(client: TestClient) -> None:
    setup = client.get("/setup")
    assert 'class="auth-card"' in setup.text
    failed = client.post("/setup", data={"password": "a", "password_confirm": "b"})
    doc = page(failed)
    assert doc.text("error-password_confirm") == "Passwords don't match"
    client.post(
        "/setup", data={"password": "pw-long-enough-1", "password_confirm": "pw-long-enough-1"}
    )
    client.post("/logout")
    login = client.get("/login")
    assert 'class="auth-card"' in login.text
    bad = client.post("/login", data={"password": "wrong"})
    assert page(bad).one("login-error") is not None
