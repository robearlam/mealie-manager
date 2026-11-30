"""The denied-URLs section of the settings page (F07)."""

import datetime as dt

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import DeniedUrl
from tests.acceptance.helpers import page

HX = {"HX-Request": "true"}


def _deny(app: FastAPI, *urls: str) -> None:
    with app.state.session_factory() as session:
        for url in urls:
            session.add(DeniedUrl(url=url, denied_at=dt.datetime(2026, 11, 1, tzinfo=dt.UTC)))
        session.commit()


def _stored(app: FastAPI) -> list[str]:
    with app.state.session_factory() as session:
        return list(session.scalars(select(DeniedUrl.url)))


def test_settings_page_shows_the_count(logged_in_client: TestClient, app: FastAPI) -> None:
    assert page(logged_in_client.get("/settings")).text("denied-urls-count") == "No denied URLs"
    _deny(app, "https://a.test/x")
    assert page(logged_in_client.get("/settings")).text("denied-urls-count") == "1 denied URL"
    _deny(app, "https://a.test/y")
    assert page(logged_in_client.get("/settings")).text("denied-urls-count") == "2 denied URLs"


def test_clear_empties_the_table_and_reports_it(logged_in_client: TestClient, app: FastAPI) -> None:
    _deny(app, "https://a.test/x", "https://a.test/y")
    response = logged_in_client.post("/settings/denied-urls/clear")
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("denied-urls-status") == "Cleared 2 denied URLs"
    assert doc.text("denied-urls-count") == "No denied URLs"
    assert doc.has("denied-urls-form")
    assert _stored(app) == []
    assert page(logged_in_client.get("/settings")).text("denied-urls-count") == "No denied URLs"


def test_clear_returns_the_partial_for_htmx(logged_in_client: TestClient, app: FastAPI) -> None:
    _deny(app, "https://a.test/x")
    response = logged_in_client.post("/settings/denied-urls/clear", headers=HX)
    assert response.text.lstrip().startswith('<section id="denied-urls">')
    assert "<html" not in response.text
    assert page(response).text("denied-urls-status") == "Cleared 1 denied URL"


def test_clear_with_nothing_to_clear_shows_the_none_text(logged_in_client: TestClient) -> None:
    response = logged_in_client.post("/settings/denied-urls/clear", headers=HX)
    assert response.status_code == 200
    assert page(response).text("denied-urls-status") == "No denied URLs"


def test_clear_button_is_disabled_when_nothing_is_denied(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    html = logged_in_client.get("/settings").text
    assert "disabled" in html.split('data-testid="denied-urls-form"')[1].split("</form>")[0]
    _deny(app, "https://a.test/x")
    html = logged_in_client.get("/settings").text
    assert "disabled" not in html.split('data-testid="denied-urls-form"')[1].split("</form>")[0]
