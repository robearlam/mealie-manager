import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from mealie_manager.clock import FixedClock
from mealie_manager.config import Settings
from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.main import Overrides, create_app
from mealie_manager.security import encrypt
from mealie_manager.services.settings import MealieSettingsService, PlanningSettingsService
from tests.acceptance.helpers import page, post_plan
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
    assert doc.text("mealie-url") == fake_mealie.base_url
    assert doc.text("mealie-key-mask") == "••••1234"
    assert doc.named("input", "base_url") == []
    assert [e for e in doc.named("input", "api_key") if "mealie" in (e.attrs.get("id") or "")] == []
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


@pytest.mark.parametrize("path", ["/settings/mealie", "/settings/mealie/test"])
def test_unparseable_url_is_unreachable_not_a_500(
    authed_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, path: str
) -> None:
    response = authed_client.post(path, data=_form(fake_mealie, base_url="http://[abc"))
    assert response.status_code == 200
    assert page(response).text("mealie-status") == "Could not reach Mealie at http://[abc"
    assert _stored(app) == (None, None)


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
    assert partial.text.lstrip().startswith('<p id="mealie-test-result" role="status"')
    assert "<input" not in partial.text
    assert "<form" not in partial.text
    assert "<html" in full.text
    assert 'id="mealie-settings"' in full.text


def test_htmx_test_validation_failure_is_a_422_status_line(
    authed_client: TestClient, fake_mealie: FakeMealie
) -> None:
    response = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": "", "api_key": "k"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 422
    assert response.text.lstrip().startswith('<p id="mealie-test-result"')
    assert page(response).text("mealie-status") == "Enter the Mealie URL"
    assert page(response).one("mealie-status").attrs["data-status"] == "error"
    assert fake_mealie.requests == []


@pytest.mark.parametrize("headers", [{}, {"HX-Request": "true"}])
def test_bodyless_test_checks_the_saved_connection(
    logged_in_client: TestClient, headers: dict[str, str]
) -> None:
    response = logged_in_client.post("/settings/mealie/test", headers=headers)
    assert response.status_code == 200
    assert page(response).text("mealie-status").startswith("Connected")


def test_bodyless_test_with_nothing_saved_is_still_a_422(authed_client: TestClient) -> None:
    response = authed_client.post("/settings/mealie/test")
    assert response.status_code == 422
    assert page(response).text("error-base_url") == "Enter the Mealie URL"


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


# -- keys with non-ASCII characters (ADR-019) ----------------------------------------------

BAD_KEY = "sk-abc" + chr(0x201D) + "def"
BAD_CHARACTERS = "The API key contains characters a key can't have. Paste the key again."


def _store_bad_key(app: FastAPI, fake: FakeMealie, secret_key: str) -> None:
    with app.state.session_factory() as session:
        SettingsRepository(session).set_mealie_connection(
            fake.base_url, encrypt(secret_key, BAD_KEY)
        )
        session.commit()


@pytest.mark.parametrize(
    ("path", "data", "headers"),
    [
        ("/settings/mealie", {"base_url": "https://mealie.example.com", "api_key": ""}, {}),
        ("/settings/mealie/test", {"base_url": "https://mealie.example.com", "api_key": ""}, {}),
        ("/settings/mealie/test", {}, {"HX-Request": "true"}),
    ],
)
def test_stored_non_ascii_key_is_refused_without_a_request(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    secret_key: str,
    path: str,
    data: dict[str, str],
    headers: dict[str, str],
) -> None:
    _store_bad_key(app, fake_mealie, secret_key)
    before = _stored(app)
    sent = len(fake_mealie.requests)

    response = logged_in_client.post(path, data=data, headers=headers)

    assert response.status_code == 200
    assert page(response).text("mealie-status") == BAD_CHARACTERS
    assert page(response).one("mealie-status").attrs["data-status"] == "error"
    assert len(fake_mealie.requests) == sent
    assert _stored(app) == before


@pytest.mark.parametrize(
    ("path", "headers"),
    [("/settings/mealie", {}), ("/settings/mealie/test", {"HX-Request": "true"})],
)
def test_typed_non_ascii_key_keeps_the_saved_connection_and_is_not_echoed(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    path: str,
    headers: dict[str, str],
) -> None:
    before = _stored(app)
    sent = len(fake_mealie.requests)

    response = logged_in_client.post(
        path, data=_form(fake_mealie, api_key=BAD_KEY), headers=headers
    )

    assert response.status_code == 200
    assert page(response).text("mealie-status") == BAD_CHARACTERS
    assert BAD_KEY not in response.text
    assert len(fake_mealie.requests) == sent
    assert _stored(app) == before
    if headers:
        assert response.text.lstrip().startswith('<p id="mealie-test-result"')


def test_stored_non_ascii_key_counts_as_not_connected(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    _store_bad_key(app, fake_mealie, secret_key)
    sent = len(fake_mealie.requests)

    with app.state.session_factory() as session:
        assert MealieSettingsService(session, secret_key).connection() is None
    response = post_plan(logged_in_client)

    assert response.status_code < 500
    assert len(fake_mealie.requests) == sent


# -- planning settings (F12) ---------------------------------------------------------------


def _planning(**overrides: str) -> dict[str, str]:
    data = {"no_repeat_days": "21", "suggestion_count": "5", "staples": "rice\nsalt"}
    return data | overrides


def _stored_planning(app: FastAPI) -> tuple[int, int, list[str]]:
    with app.state.session_factory() as session:
        view = PlanningSettingsService(session).view()
    return view.no_repeat_days, view.suggestion_count, list(view.staples)


def test_planning_post_is_guarded_by_the_login_redirect(client: TestClient) -> None:
    before = client.post("/settings/planning", data=_planning(), follow_redirects=False)
    assert (before.status_code, before.headers["location"]) == (303, "/setup")
    client.post("/setup", data={"password": "pw", "password_confirm": "pw"})
    client.post("/logout")
    after = client.post("/settings/planning", data=_planning(), follow_redirects=False)
    assert (after.status_code, after.headers["location"]) == (303, "/login")


def test_planning_save_stores_values_and_reports_it(
    authed_client: TestClient, app: FastAPI
) -> None:
    response = authed_client.post("/settings/planning", data=_planning())
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("planning-status") == "Planning settings saved"
    assert _stored_planning(app) == (21, 5, ["rice", "salt"])


def test_planning_section_shows_defaults_on_first_view(authed_client: TestClient) -> None:
    doc = page(authed_client.get("/settings"))
    assert doc.named("input", "no_repeat_days")[0].attrs["value"] == "14"
    assert doc.named("input", "suggestion_count")[0].attrs["value"] == "3"
    staples = doc.named("textarea", "staples")[0]
    assert staples.text.split() == [
        "salt",
        "pepper",
        "black",
        "pepper",
        "olive",
        "oil",
        "vegetable",
        "oil",
        "water",
    ]
    assert doc.text("planning-status") == ""


def test_planning_staples_are_normalised_deduplicated_and_shown_one_per_line(
    authed_client: TestClient, app: FastAPI
) -> None:
    data = _planning(staples="Salt\n  Olive   Oil\nsalt\n\n")
    response = authed_client.post("/settings/planning", data=data)
    assert _stored_planning(app)[2] == ["salt", "olive oil"]
    assert ">salt\nolive oil</textarea>" in response.text


@pytest.mark.parametrize("days", ["366", "400", "-1", "abc", ""])
def test_planning_bad_no_repeat_days_is_422_and_stores_nothing(
    authed_client: TestClient, app: FastAPI, days: str
) -> None:
    response = authed_client.post("/settings/planning", data=_planning(no_repeat_days=days))
    assert response.status_code == 422
    doc = page(response)
    assert doc.text("error-no_repeat_days") == "Must be between 0 and 365"
    assert not doc.has("error-suggestion_count")
    assert doc.named("input", "suggestion_count")[0].attrs["value"] == "5"
    assert _stored_planning(app)[:2] == (14, 3)


def test_planning_bad_suggestion_count_is_422_and_stores_nothing(
    authed_client: TestClient, app: FastAPI
) -> None:
    response = authed_client.post("/settings/planning", data=_planning(suggestion_count="11"))
    assert response.status_code == 422
    assert page(response).text("error-suggestion_count") == "Must be between 0 and 10"
    assert _stored_planning(app)[:2] == (14, 3)


def test_planning_boundaries_are_accepted(authed_client: TestClient, app: FastAPI) -> None:
    low = _planning(no_repeat_days="0", suggestion_count="0")
    high = _planning(no_repeat_days="365", suggestion_count="10")
    assert authed_client.post("/settings/planning", data=low).status_code == 200
    assert _stored_planning(app)[:2] == (0, 0)
    assert authed_client.post("/settings/planning", data=high).status_code == 200
    assert _stored_planning(app)[:2] == (365, 10)


def test_planning_htmx_gets_partial_and_plain_post_gets_full_page(
    authed_client: TestClient,
) -> None:
    partial = authed_client.post(
        "/settings/planning", data=_planning(), headers={"HX-Request": "true"}
    )
    full = authed_client.post("/settings/planning", data=_planning())
    assert partial.status_code == full.status_code == 200
    assert "<html" not in partial.text
    assert 'id="planning-settings"' in partial.text
    assert "<html" in full.text
    assert 'id="planning-settings"' in full.text
    assert 'id="mealie-settings"' in full.text


def test_planning_section_shows_stored_values(authed_client: TestClient) -> None:
    authed_client.post("/settings/planning", data=_planning())
    doc = page(authed_client.get("/settings"))
    assert doc.named("input", "no_repeat_days")[0].attrs["value"] == "21"
    assert doc.named("input", "suggestion_count")[0].attrs["value"] == "5"
    assert doc.named("textarea", "staples")[0].text == "rice salt"


def test_logged_in_client_has_saved_connection(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc = page(logged_in_client.get("/settings"))
    assert doc.text("mealie-url") == fake_mealie.base_url
    assert doc.text("mealie-key-mask") == "••••-key"


# -- Restyle (T029): sections, ids, status state ---------------------------------------------

_HX = {"HX-Request": "true"}
_PLANNING = {"no_repeat_days": "14", "suggestion_count": "3", "staples": "salt"}


def test_settings_sections_keep_ids_and_test_ids(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/settings"))
    ids = {e.attrs.get("id") for e in doc.elements}
    assert {
        "mealie-settings",
        "ai-providers",
        "planning-settings",
        "site-settings",
        "denied-urls",
    } <= ids
    for testid in (
        "mealie-card",
        "mealie-status",
        "mealie-key-mask",
        "providers-status",
        "provider-anthropic-form",
        "provider-anthropic-status",
        "planning-form",
        "planning-status",
        "site-form",
        "sites-status",
        "denied-urls-count",
        "denied-urls-form",
        "denied-urls-status",
    ):
        assert doc.has(testid), testid
    logged_in_client.post("/settings/mealie/delete")
    fresh = page(logged_in_client.get("/settings"))
    assert fresh.has("mealie-form")
    assert {
        fresh.one("mealie-form").attrs["hx-target"],
        doc.one("planning-form").attrs["hx-target"],
        doc.one("site-form").attrs["hx-target"],
        doc.one("denied-urls-form").attrs["hx-target"],
        doc.one("provider-anthropic-form").attrs["hx-target"],
    } == {
        "#mealie-settings",
        "#planning-settings",
        "#site-settings",
        "#denied-urls",
        "#ai-providers",
    }


def test_htmx_section_responses_are_the_sec_section(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    cases = {
        "mealie-settings": logged_in_client.get("/settings/mealie", headers=_HX),
        "planning-settings": logged_in_client.post(
            "/settings/planning", data=_PLANNING, headers=_HX
        ),
        "site-settings": logged_in_client.post(
            "/settings/sites", data={"domain": "example.com", "rule": "allow"}, headers=_HX
        ),
        "denied-urls": logged_in_client.post("/settings/denied-urls/clear", headers=_HX),
    }
    for section_id, response in cases.items():
        assert "<html" not in response.text
        assert response.text.lstrip().startswith(f'<section id="{section_id}" class="sec"')


def test_status_state_attribute_follows_the_result(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    ok = logged_in_client.post("/settings/mealie/test", data=_form(fake_mealie))
    assert page(ok).one("mealie-status").attrs.get("data-status") == "success"
    bad = logged_in_client.post("/settings/mealie/test", data=_form(fake_mealie, api_key="wrong"))
    assert page(bad).one("mealie-status").attrs.get("data-status") == "error"
    saved = logged_in_client.post("/settings/planning", data=_PLANNING)
    assert page(saved).one("planning-status").attrs.get("data-status") == "success"


def test_site_rows_show_rule_and_pill_text(logged_in_client: TestClient) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "a.example", "rule": "allow"})
    logged_in_client.post("/settings/sites", data={"domain": "b.example", "rule": "deny"})
    doc = page(logged_in_client.get("/settings"))
    assert doc.one("site-rule-a.example").attrs["data-rule"] == "allow"
    assert "Always allow" in doc.one("site-rule-a.example").text
    assert doc.one("site-rule-b.example").attrs["data-rule"] == "deny"
    assert "Always deny" in doc.one("site-rule-b.example").text


def test_password_inputs_stay_empty_and_key_is_masked(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/settings"))
    for element in doc.elements:
        if element.tag == "input" and element.attrs.get("type") == "password":
            assert not element.attrs.get("value")
    assert doc.text("mealie-key-mask").startswith("••••")
