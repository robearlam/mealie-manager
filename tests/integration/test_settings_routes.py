import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from mealie_manager.clock import FixedClock
from mealie_manager.config import Settings
from mealie_manager.main import Overrides, create_app
from tests.acceptance.helpers import page
from tests.fakes.fake_mealie import FakeMealie

KEY = "sk-secret-key-ABCD1234"
UNREADABLE = "Stored key can't be read (secret key changed) — enter it again"


def _form(fake: FakeMealie, **overrides: str) -> dict[str, str]:
    return {"base_url": fake.base_url, "api_key": fake.api_key, **overrides}


def _stored(app: FastAPI) -> tuple[str | None, str | None]:
    with app.state.engine.connect() as conn:
        row = conn.execute(
            text("SELECT mealie_base_url, mealie_api_key_enc FROM app_settings")
        ).one()
    return row[0], row[1]


def test_guest_is_redirected_from_all_settings_routes(
    client: TestClient, fake_mealie: FakeMealie
) -> None:
    for path in ("/settings/mealie", "/settings/mealie/test"):
        response = client.post(path, data=_form(fake_mealie), follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] in ("/login", "/setup")


def test_test_success_shows_version_and_count_and_writes_nothing(
    authed_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("A", ["x"])
    fake_mealie.add_recipe("B", ["y"])
    response = authed_client.post("/settings/mealie/test", data=_form(fake_mealie))
    assert response.status_code == 200
    assert page(response).text("mealie-status") == "Connected — Mealie v2.8.0, 2 recipes"
    assert _stored(app) == (None, None)


def test_save_success_persists_and_get_shows_masked_key(
    authed_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_mealie.api_key = KEY
    caplog.set_level(logging.DEBUG)
    response = authed_client.post("/settings/mealie", data=_form(fake_mealie))
    assert page(response).text("mealie-status") == "Connected — Mealie v2.8.0, 0 recipes. Saved."
    shown = authed_client.get("/settings")
    doc = page(shown)
    assert doc.named("input", "base_url")[0].attrs["value"] == fake_mealie.base_url
    assert doc.text("mealie-key-masked") == "Saved key: ••••1234"
    assert doc.named("input", "api_key")[0].attrs["type"] == "password"
    assert not doc.named("input", "api_key")[0].attrs.get("value")
    assert doc.text("mealie-status") == "Connection saved"
    url, token = _stored(app)
    assert url == fake_mealie.base_url
    assert token is not None
    for body in (response.text, shown.text, token):
        assert KEY not in body
    assert all(KEY not in record.getMessage() for record in caplog.records)


def test_trailing_slash_is_saved_without_it(
    authed_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    authed_client.post(
        "/settings/mealie", data=_form(fake_mealie, base_url="  https://mealie.example.com/ ")
    )
    assert _stored(app)[0] == "https://mealie.example.com"


def test_rejected_key_does_not_overwrite_saved_connection(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    before = _stored(app)
    response = logged_in_client.post("/settings/mealie", data=_form(fake_mealie, api_key="bad"))
    assert page(response).text("mealie-status") == "Mealie rejected the API key (401)"
    assert _stored(app) == before


def test_unreachable_and_old_version_and_api_error_messages(
    authed_client: TestClient, fake_mealie: FakeMealie
) -> None:
    unreachable = authed_client.post(
        "/settings/mealie", data=_form(fake_mealie, base_url="https://nowhere.example.org/")
    )
    assert unreachable.status_code == 200
    assert page(unreachable).text("mealie-status") == (
        "Could not reach Mealie at https://nowhere.example.org"
    )
    fake_mealie.version = "v1.12.0"
    old = authed_client.post("/settings/mealie/test", data=_form(fake_mealie))
    assert page(old).text("mealie-status") == "Mealie v2 or later is required (found v1.12.0)"


def test_blank_key_uses_stored_key(logged_in_client: TestClient, fake_mealie: FakeMealie) -> None:
    fake_mealie.requests.clear()
    response = logged_in_client.post("/settings/mealie/test", data=_form(fake_mealie, api_key=""))
    assert "Connected" in page(response).text("mealie-status")


@pytest.mark.parametrize(
    ("data", "testid", "message"),
    [
        ({"base_url": "", "api_key": "k"}, "error-base_url", "Enter the Mealie URL"),
        (
            {"base_url": "ftp://x", "api_key": "k"},
            "error-base_url",
            "Enter a URL starting with http:// or https://",
        ),
        (
            {"base_url": "https://mealie.example.com", "api_key": ""},
            "error-api_key",
            "Enter the API key",
        ),
    ],
)
@pytest.mark.parametrize("path", ["/settings/mealie", "/settings/mealie/test"])
def test_validation_errors_are_422_and_make_no_request(
    authed_client: TestClient,
    fake_mealie: FakeMealie,
    path: str,
    data: dict[str, str],
    testid: str,
    message: str,
) -> None:
    response = authed_client.post(path, data=data)
    assert response.status_code == 422
    assert page(response).text(testid) == message
    assert fake_mealie.requests == []


def test_htmx_gets_partial_and_plain_post_gets_full_page(
    authed_client: TestClient, fake_mealie: FakeMealie
) -> None:
    partial = authed_client.post(
        "/settings/mealie/test", data=_form(fake_mealie), headers={"HX-Request": "true"}
    )
    full = authed_client.post("/settings/mealie/test", data=_form(fake_mealie))
    assert partial.status_code == full.status_code == 200
    assert "<html" not in partial.text
    assert 'id="mealie-settings"' in partial.text
    assert "<html" in full.text
    assert 'id="mealie-settings"' in full.text


def test_changed_secret_key_shows_message_and_allows_re_entry(
    tmp_path: Path, fake_mealie: FakeMealie, clock: FixedClock, secret_key: str
) -> None:
    data_dir = tmp_path / "shared"

    def build(secret: str) -> TestClient:
        settings = Settings(secret_key=secret, data_dir=data_dir)
        overrides = Overrides(clock=clock, mealie_transport=fake_mealie.transport)
        return TestClient(create_app(settings, overrides))

    first = build(secret_key)
    first.post("/setup", data={"password": "pw", "password_confirm": "pw"})
    first.post("/settings/mealie", data=_form(fake_mealie))

    second = build(secret_key + "-changed")
    second.post("/login", data={"password": "pw"})
    shown = second.get("/settings")
    assert shown.status_code == 200
    assert page(shown).text("mealie-status") == UNREADABLE
    tested = second.post("/settings/mealie/test", data=_form(fake_mealie, api_key=""))
    assert page(tested).text("mealie-status") == UNREADABLE
    saved = second.post("/settings/mealie", data=_form(fake_mealie))
    assert page(saved).text("mealie-status").endswith("Saved.")
    assert page(second.get("/settings")).text("mealie-status") == "Connection saved"


def test_logged_in_client_has_saved_connection(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc = page(logged_in_client.get("/settings"))
    assert doc.named("input", "base_url")[0].attrs["value"] == fake_mealie.base_url
    assert doc.text("mealie-key-masked") == "Saved key: ••••-key"
