import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.acceptance.helpers import Page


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


def test_pico_is_vendored_served_and_linked_before_app_css(
    app: FastAPI, client: TestClient
) -> None:
    """ADR-001 (amended): Pico.css classless v2.0.6 is the styling layer, vendored, no CDN."""
    response = client.get("/static/pico.classless.min.css")
    assert response.status_code == 200
    assert "Pico CSS" in response.text[:200]
    assert "v2.0.6" in response.text[:200]
    html = app.state.templates.get_template("base.html").render()
    assert html.index("/static/pico.classless.min.css") < html.index("/static/app.css")
    assert "https://" not in "".join(line for line in html.splitlines() if "stylesheet" in line)
