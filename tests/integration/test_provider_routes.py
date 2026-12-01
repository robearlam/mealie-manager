import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.llm.registry import PROVIDERS, create_finder
from mealie_manager.config import PREFERRED_MODELS, Settings
from mealie_manager.db.models import LlmProvider
from mealie_manager.main import Overrides, create_app
from mealie_manager.messages import (
    ENTER_API_KEY,
    MODEL_PICKED_LATER,
    PROVIDER_REMOVED,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import encrypt
from tests.acceptance.helpers import link_provider, page
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder

SECRET = "sk-secret-ABCD1234"


def _rows(app: FastAPI) -> dict[str, str | None]:
    with app.state.session_factory() as db:
        return {row.provider: row.chosen_model for row in db.scalars(select(LlmProvider)).all()}


def _row_count(app: FastAPI) -> int:
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(LlmProvider)) or 0


def test_guest_is_redirected_from_provider_routes(client: TestClient, app: FastAPI) -> None:
    for path in (
        "/settings/providers/anthropic",
        "/settings/providers/anthropic/test",
        "/settings/providers/anthropic/delete",
    ):
        response = client.post(path, data={"api_key": "k"}, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] in ("/login", "/setup")
    assert _row_count(app) == 0


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("/settings/providers/nope", {"api_key": "k"}),
        ("/settings/providers/nope/test", {"api_key": "k"}),
        ("/settings/providers/nope/delete", {}),
    ],
)
def test_unknown_provider_is_404(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_finder: FakeUrlFinder,
    path: str,
    data: dict[str, str],
) -> None:
    response = logged_in_client.post(path, data=data)
    assert response.status_code == 404
    assert _row_count(app) == 0
    assert fake_finder.key_checks == []


def test_active_provider_route_is_gone(logged_in_client: TestClient) -> None:
    response = logged_in_client.post("/settings/providers/active", data={"provider": "openai"})
    assert response.status_code in (404, 405)


def test_settings_page_lists_every_provider_unlinked_without_model_or_active_fields(
    logged_in_client: TestClient,
) -> None:
    doc = page(logged_in_client.get("/settings"))
    assert not doc.has("active-provider")
    assert not doc.has("provider-model")
    for name in PROVIDERS:
        assert doc.text(f"provider-{name}-status") == "Not linked"
        assert not doc.has(f"provider-{name}-key-masked")
    for field in ("model", "chosen_model", "active"):
        assert doc.named("input", field) == []
        assert doc.named("select", field) == []
    assert "Make active" not in logged_in_client.get("/settings").text


def test_valid_key_shows_valid_and_the_model_and_writes_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-good-1234"}
    )
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("provider-anthropic-status") == PROVIDER_VALID
    assert doc.text("provider-model") == "Model: m1"
    assert fake_finder.key_checks == ["sk-good-1234"]
    assert _row_count(app) == 0


def test_two_test_presses_make_two_checks(
    logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    for _ in range(2):
        logged_in_client.post("/settings/providers/openai/test", data={"api_key": "k"})
    assert fake_finder.key_checks == ["k", "k"]


def test_rejected_key_is_a_200_result(
    logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    fake_finder.rejected_keys = {"sk-bad"}
    response = logged_in_client.post("/settings/providers/openai/test", data={"api_key": "sk-bad"})
    assert response.status_code == 200
    assert page(response).text("provider-openai-status") == "OpenAI rejected the API key"


def test_unavailable_provider_is_a_200_result(app: FastAPI, authed_client: TestClient) -> None:
    class Down:
        def list_models(self) -> list[str]:
            raise LlmUnavailableError("Gemini", 503)

    app.state.finder_factory = lambda *_: Down()
    response = authed_client.post("/settings/providers/gemini/test", data={"api_key": "k"})
    assert response.status_code == 200
    assert page(response).text("provider-gemini-status") == "Gemini returned an error (503)"


def test_test_with_blank_key_uses_the_stored_key(
    logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": "sk-stored"})
    fake_finder.key_checks.clear()
    logged_in_client.post("/settings/providers/openai/test", data={"api_key": ""})
    assert fake_finder.key_checks == ["sk-stored"]


def test_test_with_blank_key_and_nothing_stored_is_422(
    logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    response = logged_in_client.post("/settings/providers/openai/test", data={"api_key": ""})
    assert response.status_code == 422
    assert page(response).text("error-api_key") == ENTER_API_KEY
    assert fake_finder.key_checks == []


def test_test_with_unreadable_stored_key(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    with app.state.session_factory() as db:
        db.add(LlmProvider(provider="openai", api_key_enc=encrypt("a-different-secret-" * 3, "k")))
        db.commit()
    response = logged_in_client.post("/settings/providers/openai/test", data={"api_key": ""})
    assert response.status_code == 200
    assert page(response).text("provider-openai-status") == STORED_KEY_UNREADABLE
    assert fake_finder.key_checks == []
    doc = page(logged_in_client.get("/settings"))
    assert doc.text("provider-openai-status") == STORED_KEY_UNREADABLE


def test_save_stores_key_and_the_chosen_model(logged_in_client: TestClient, app: FastAPI) -> None:
    response = logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET})
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("provider-openai-status") == PROVIDER_SAVED
    assert doc.text("provider-model") == "Model: o1"
    assert _rows(app) == {"openai": "o1"}
    assert page(logged_in_client.get("/settings")).text("provider-model") == "Model: o1"


def test_a_stray_model_field_is_ignored(logged_in_client: TestClient, app: FastAPI) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET, "model": "gpt-x"})
    assert _rows(app) == {"openai": "o1"}


def test_save_with_no_preferred_model_available_stores_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    fake_finder.available_models = ["other"]
    response = logged_in_client.post("/settings/providers/anthropic", data={"api_key": SECRET})
    assert response.status_code == 200
    expected = "None of the models Mealie Manager uses are available to this Anthropic key"
    assert page(response).text("provider-anthropic-status") == expected
    assert _row_count(app) == 0


def test_blank_key_keeps_stored_key_and_picks_again(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET})
    fake_finder.available_models = ["o2"]
    response = logged_in_client.post("/settings/providers/openai", data={"api_key": ""})
    assert response.status_code == 200
    assert _rows(app) == {"openai": "o2"}
    assert (
        page(logged_in_client.get("/settings"))
        .text("provider-openai-key-masked")
        .endswith("••••1234")
    )


def test_blank_key_with_nothing_stored_is_422(logged_in_client: TestClient, app: FastAPI) -> None:
    response = logged_in_client.post("/settings/providers/openai", data={"api_key": ""})
    assert response.status_code == 422
    assert page(response).text("error-api_key") == ENTER_API_KEY
    assert _row_count(app) == 0


def test_second_provider_is_refused_with_422(logged_in_client: TestClient, app: FastAPI) -> None:
    link_provider(logged_in_client, "anthropic", "k1")
    response = logged_in_client.post("/settings/providers/openai", data={"api_key": "k2"})
    assert response.status_code == 422
    expected = "Remove Anthropic before linking another provider"
    assert page(response).text("error-provider") == expected
    assert _rows(app) == {"anthropic": "m1"}


def test_only_the_linked_provider_section_is_shown(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client, "gemini", "k1")
    doc = page(logged_in_client.get("/settings"))
    assert doc.has("provider-gemini")
    assert not doc.has("provider-anthropic")
    assert not doc.has("provider-openai")


def test_row_without_a_model_shows_a_plain_hint(logged_in_client: TestClient, app: FastAPI) -> None:
    with app.state.session_factory() as db:
        db.add(LlmProvider(provider="openai", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live-1234")))
        db.commit()
    response = logged_in_client.get("/settings")
    assert not page(response).has("provider-model")
    assert MODEL_PICKED_LATER in response.text


def test_saved_key_is_masked_everywhere(
    logged_in_client: TestClient, app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    responses = [
        logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET}),
        logged_in_client.post("/settings/providers/openai/test", data={"api_key": SECRET}),
        logged_in_client.get("/settings"),
        logged_in_client.post("/settings/providers/anthropic", data={"api_key": ""}),
        logged_in_client.post("/settings/providers/openai/delete"),
    ]
    for response in responses:
        assert SECRET not in response.text
    assert "••••1234" in responses[0].text
    assert "••••1234" in responses[2].text
    assert SECRET not in caplog.text
    assert _row_count(app) == 0


def test_key_inputs_render_empty_and_short_keys_show_bullets_only(
    logged_in_client: TestClient,
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": "abc"})
    doc = page(logged_in_client.get("/settings"))
    keys = [
        e
        for e in doc.named("input", "api_key")
        if (e.attrs.get("id") or "").startswith("provider-")
    ]
    assert len(keys) == 1
    assert all(e.attrs.get("value") == "" for e in keys)
    assert doc.text("provider-openai-key-masked") == "Saved key: ••••"


def test_stored_key_is_encrypted(logged_in_client: TestClient, app: FastAPI) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET})
    with app.state.session_factory() as db:
        stored = db.scalars(select(LlmProvider.api_key_enc)).one()
    assert SECRET not in stored


def test_delete_unlinks_and_shows_every_provider_again(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    link_provider(logged_in_client, "anthropic", "k1")
    response = logged_in_client.post("/settings/providers/anthropic/delete")
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("providers-status") == PROVIDER_REMOVED
    assert all(doc.has(f"provider-{name}") for name in PROVIDERS)
    assert _row_count(app) == 0


def test_delete_of_unlinked_provider_is_200(logged_in_client: TestClient) -> None:
    assert logged_in_client.post("/settings/providers/openai/delete").status_code == 200


def test_htmx_gets_the_partial_and_others_the_full_page(logged_in_client: TestClient) -> None:
    partial = logged_in_client.post(
        "/settings/providers/openai", data={"api_key": "k"}, headers={"HX-Request": "true"}
    )
    assert "<html" not in partial.text
    assert page(partial).has("provider-openai")
    full = logged_in_client.post("/settings/providers/openai", data={"api_key": "k"})
    assert "<html" in full.text


def test_provider_sections_do_not_break_other_forms(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/settings/planning",
        data={"no_repeat_days": "x", "suggestion_count": "3", "staples": ""},
    )
    assert response.status_code == 422
    assert page(response).has("provider-anthropic")


def test_app_uses_create_finder_and_preferred_models_without_an_override(tmp_path: Path) -> None:
    settings = Settings(secret_key=TEST_SECRET_KEY, data_dir=tmp_path / "data")
    app = create_app(settings)
    assert app.state.finder_factory is create_finder
    assert app.state.preferred_models is PREFERRED_MODELS


def test_app_uses_the_overridden_finder_factory(
    app: FastAPI, logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    assert app.state.finder_factory is not create_finder
    logged_in_client.post("/settings/providers/openai/test", data={"api_key": "k"})
    assert (fake_finder.provider, fake_finder.api_key) == ("openai", "k")


def test_overrides_default_has_no_factory() -> None:
    assert Overrides().finder_factory is None
    assert Overrides().preferred_models is None
