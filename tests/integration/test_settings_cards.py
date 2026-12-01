"""The Mealie and AI summary cards, the confirmed Remove prompts and the guarded routes (T034)."""

import datetime as dt
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from mealie_manager.clock import FixedClock
from mealie_manager.config import Settings
from mealie_manager.db.models import (
    IngredientClassification,
    LlmProvider,
    Plan,
    RecipeClassification,
)
from mealie_manager.main import Overrides, create_app
from tests.acceptance.helpers import link_provider, page, post_plan
from tests.fakes.fake_mealie import FakeMealie

KEY = "secret-wxyz"
HX = {"HX-Request": "true"}


def _mealie_row(app: FastAPI) -> tuple[str | None, str | None]:
    with app.state.engine.connect() as conn:
        row = conn.execute(
            text("SELECT mealie_base_url, mealie_api_key_enc FROM app_settings")
        ).one()
    return row[0], row[1]


def _count(app: FastAPI, model: type) -> int:
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(model)) or 0


def _providers(app: FastAPI) -> list[tuple[str, str, str | None]]:
    with app.state.session_factory() as db:
        rows = db.scalars(select(LlmProvider)).all()
        return [(row.provider, row.api_key_enc, row.chosen_model) for row in rows]


def _save(client: TestClient, fake_mealie: FakeMealie) -> None:
    fake_mealie.api_key = KEY
    client.post("/settings/mealie", data={"base_url": fake_mealie.base_url, "api_key": KEY})


def test_not_saved_renders_the_form_with_empty_key(authed_client: TestClient) -> None:
    doc = page(authed_client.get("/settings/mealie"))
    assert doc.has("mealie-form")
    assert not doc.has("mealie-card")
    key = doc.named("input", "api_key")[0]
    assert key.attrs["type"] == "password"
    assert not key.attrs.get("value")


def test_saved_renders_the_card_without_inputs_or_the_key(
    authed_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _save(authed_client, fake_mealie)
    response = authed_client.get("/settings/mealie", headers=HX)
    assert response.text.lstrip().startswith('<section id="mealie-settings" class="sec"')
    doc = page(response)
    assert doc.text("mealie-url") == fake_mealie.base_url
    assert doc.text("mealie-key-mask") == "••••wxyz"
    assert doc.has("mealie-remove")
    assert "<input" not in response.text
    assert KEY not in response.text


def test_unreadable_stored_key_renders_the_form_with_the_message(
    tmp_path: Path, fake_mealie: FakeMealie, clock: FixedClock, secret_key: str
) -> None:
    def build(secret: str) -> TestClient:
        settings = Settings(secret_key=secret, data_dir=tmp_path / "shared")
        overrides = Overrides(clock=clock, mealie_transport=fake_mealie.transport)
        return TestClient(create_app(settings, overrides))

    first = build(secret_key)
    first.post("/setup", data={"password": "pw", "password_confirm": "pw"})
    _save(first, fake_mealie)
    second = build(secret_key + "-changed")
    second.post("/login", data={"password": "pw"})
    doc = page(second.get("/settings"))
    assert doc.has("mealie-form")
    assert not doc.has("mealie-card")
    assert "can't be read" in doc.text("mealie-status")


def test_mealie_remove_prompt_and_cancel_change_nothing(
    authed_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    _save(authed_client, fake_mealie)
    card_before = authed_client.get("/settings/mealie").text
    rows_before = _mealie_row(app)

    prompt = authed_client.get("/settings/mealie/remove", headers=HX)

    doc = page(prompt)
    assert doc.text("mealie-remove-prompt") == "Remove this Mealie connection?"
    assert doc.has("mealie-remove-confirm")
    assert doc.has("mealie-remove-cancel")
    assert not doc.has("mealie-card")
    assert doc.one("mealie-remove-cancel").attrs["hx-get"] == "/settings/mealie"
    assert _mealie_row(app) == rows_before
    assert authed_client.get("/settings/mealie").text == card_before
    assert _mealie_row(app) == rows_before


def test_mealie_remove_with_nothing_saved_shows_the_form(authed_client: TestClient) -> None:
    doc = page(authed_client.get("/settings/mealie/remove"))
    assert doc.has("mealie-form")
    assert not doc.has("mealie-remove-prompt")


def test_mealie_delete_clears_only_the_connection_and_keeps_plans(
    authed_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    _save(authed_client, fake_mealie)
    link_provider(authed_client)
    post_plan(authed_client)
    plans = _count(app, Plan)
    assert plans == 1
    providers = _providers(app)

    response = authed_client.post("/settings/mealie/delete")

    assert response.status_code == 200
    doc = page(response)
    assert doc.has("mealie-form")
    assert doc.text("mealie-status") == "Mealie connection removed"
    assert _mealie_row(app) == (None, None)
    assert _count(app, Plan) == plans
    assert _providers(app) == providers
    assert authed_client.post("/settings/mealie/delete").status_code == 200


def test_provider_remove_cancel_changes_nothing(logged_in_client: TestClient, app: FastAPI) -> None:
    link_provider(logged_in_client, "anthropic", "sk-test-1234")
    card_before = logged_in_client.get("/settings/providers").text
    rows_before = _providers(app)

    prompt = logged_in_client.get("/settings/providers/anthropic/remove", headers=HX)

    doc = page(prompt)
    assert doc.text("provider-remove-prompt") == "Remove Anthropic?"
    assert doc.one("provider-remove-confirm").attrs["action"] == (
        "/settings/providers/anthropic/delete"
    )
    assert doc.one("provider-remove-cancel").attrs["hx-get"] == "/settings/providers"
    assert _providers(app) == rows_before
    assert logged_in_client.get("/settings/providers").text == card_before


def test_provider_delete_keeps_classification_rows(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    link_provider(logged_in_client, "anthropic", "sk-test-1234")
    with app.state.session_factory() as db:
        now = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)
        db.add(
            RecipeClassification(
                mealie_id="r1", meal_fit=["dinner"], source_updated=None, classified_at=now
            )
        )
        db.add(
            IngredientClassification(
                key="rice", canonical_name="rice", perishable=False, classified_at=now
            )
        )
        db.commit()
    recipes = _count(app, RecipeClassification)
    ingredients = _count(app, IngredientClassification)

    logged_in_client.post("/settings/providers/anthropic/delete")

    assert _count(app, LlmProvider) == 0
    assert _count(app, RecipeClassification) == recipes
    assert _count(app, IngredientClassification) == ingredients


def test_guest_is_redirected_from_the_card_routes(client: TestClient, app: FastAPI) -> None:
    for method, path in (
        ("GET", "/settings/mealie"),
        ("GET", "/settings/mealie/remove"),
        ("POST", "/settings/mealie/delete"),
        ("GET", "/settings/providers"),
        ("GET", "/settings/providers/anthropic/remove"),
    ):
        response = client.request(method, path, follow_redirects=False)
        assert response.status_code == 303, path
        assert response.headers["location"] in ("/login", "/setup")
    assert _mealie_row(app) == (None, None)
