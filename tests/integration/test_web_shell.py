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


def test_htmx_is_served(client: TestClient) -> None:
    response = client.get("/static/htmx.min.js")
    assert response.status_code == 200
    assert "htmx 2.0.4" in response.text[:200]
    assert len(response.text) > 10_000


def test_app_css_is_served(client: TestClient) -> None:
    assert client.get("/static/app.css").status_code == 200
