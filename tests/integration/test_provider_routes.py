import logging
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.llm.registry import PROVIDERS, create_finder
from mealie_manager.config import Settings
from mealie_manager.db.models import LlmProvider
from mealie_manager.main import Overrides, create_app
from mealie_manager.messages import (
    ACTIVE_PROVIDER_CHANGED,
    ACTIVE_PROVIDER_NONE,
    ENTER_API_KEY,
    PROVIDER_REMOVED,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import encrypt
from tests.acceptance.helpers import Page, link_provider, page
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder

SECRET = "sk-secret-ABCD1234"


def _rows(app: FastAPI) -> dict[str, str | None]:
    with app.state.session_factory() as db:
        return {row.provider: row.model for row in db.scalars(select(LlmProvider)).all()}


def _row_count(app: FastAPI) -> int:
    with app.state.session_factory() as db:
        return db.scalar(select(func.count()).select_from(LlmProvider)) or 0


def _active(client: TestClient) -> str:
    return page(client.get("/settings")).text("active-provider")


def _model_input(doc: Page, name: str) -> str:
    inputs = [
        e for e in doc.named("input", "model") if e.attrs.get("id") == f"provider-{name}-model"
    ]
    return inputs[0].get("value")


def test_guest_is_redirected_from_provider_routes(client: TestClient, app: FastAPI) -> None:
    for path, data in (
        ("/settings/providers/anthropic", {"api_key": "k"}),
        ("/settings/providers/anthropic/test", {"api_key": "k"}),
        ("/settings/providers/anthropic/delete", {}),
        ("/settings/providers/active", {"provider": "anthropic"}),
    ):
        response = client.post(path, data=data, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] in ("/login", "/setup")
    assert _row_count(app) == 0


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("/settings/providers/nope", {"api_key": "k"}),
        ("/settings/providers/nope/test", {"api_key": "k"}),
        ("/settings/providers/nope/delete", {}),
        ("/settings/providers/active", {"provider": "nope"}),
        ("/settings/providers/active", {"provider": ""}),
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


def test_settings_page_lists_every_provider_unlinked(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/settings"))
    assert doc.text("active-provider") == ACTIVE_PROVIDER_NONE
    for name in PROVIDERS:
        assert doc.text(f"provider-{name}-status") == "Not linked"
        assert _model_input(doc, name) == PROVIDERS[name].default_model
        assert not doc.has(f"provider-{name}-key-masked")


def test_valid_key_shows_valid_and_writes_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-good-1234", "model": ""}
    )
    assert response.status_code == 200
    assert page(response).text("provider-anthropic-status") == PROVIDER_VALID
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
        def check_key(self) -> None:
            raise LlmUnavailableError("Gemini", 503)

    app.state.finder_factory = lambda *_: Down()
    response = authed_client.post("/settings/providers/gemini/test", data={"api_key": "k"})
    assert response.status_code == 200
    assert page(response).text("provider-gemini-status") == "Gemini returned an error (503)"


def test_test_with_blank_key_uses_the_stored_key(
    logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": "sk-stored"})
    logged_in_client.post("/settings/providers/openai/test", data={"api_key": "", "model": ""})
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


def test_save_stores_key_and_model_without_checking(
    logged_in_client: TestClient, app: FastAPI, fake_finder: FakeUrlFinder
) -> None:
    response = logged_in_client.post(
        "/settings/providers/openai", data={"api_key": SECRET, "model": "gpt-x"}
    )
    assert response.status_code == 200
    assert page(response).text("provider-openai-status") == PROVIDER_SAVED
    assert _rows(app) == {"openai": "gpt-x"}
    assert fake_finder.key_checks == []
    assert _active(logged_in_client) == ACTIVE_PROVIDER_NONE
    doc = page(logged_in_client.get("/settings"))
    assert _model_input(doc, "openai") == "gpt-x"


def test_blank_or_default_model_is_stored_as_null(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": "k", "model": ""})
    assert _rows(app) == {"openai": None}
    logged_in_client.post(
        "/settings/providers/openai",
        data={"api_key": "", "model": PROVIDERS["openai"].default_model},
    )
    assert _rows(app) == {"openai": None}
    doc = page(logged_in_client.get("/settings"))
    assert _model_input(doc, "openai") == PROVIDERS["openai"].default_model


def test_blank_key_keeps_stored_key_and_updates_model(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET, "model": ""})
    response = logged_in_client.post(
        "/settings/providers/openai", data={"api_key": "", "model": "gpt-y"}
    )
    assert response.status_code == 200
    assert _rows(app) == {"openai": "gpt-y"}
    assert (
        page(logged_in_client.get("/settings"))
        .text("provider-openai-key-masked")
        .endswith("••••1234")
    )


def test_blank_key_with_nothing_stored_is_422(logged_in_client: TestClient, app: FastAPI) -> None:
    response = logged_in_client.post(
        "/settings/providers/openai", data={"api_key": "", "model": "gpt-x"}
    )
    assert response.status_code == 422
    assert page(response).text("error-api_key") == ENTER_API_KEY
    assert _row_count(app) == 0
    assert _model_input(page(response), "openai") == "gpt-x"


def test_saved_key_is_masked_everywhere(
    logged_in_client: TestClient, app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    responses = [
        logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET}),
        logged_in_client.post("/settings/providers/openai/test", data={"api_key": SECRET}),
        logged_in_client.post("/settings/providers/active", data={"provider": "openai"}),
        logged_in_client.get("/settings"),
        logged_in_client.post("/settings/providers/anthropic", data={"api_key": ""}),
        logged_in_client.post("/settings/providers/openai/delete"),
    ]
    for response in responses:
        assert SECRET not in response.text
    assert "••••1234" in responses[0].text
    assert "••••1234" in responses[3].text
    assert SECRET not in caplog.text
    with app.state.session_factory() as db:
        assert db.scalar(select(func.count()).select_from(LlmProvider)) == 0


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
    assert len(keys) == len(PROVIDERS)
    assert all(e.attrs.get("value") == "" for e in keys)
    assert doc.text("provider-openai-key-masked") == "Saved key: ••••"


def test_stored_key_is_encrypted(logged_in_client: TestClient, app: FastAPI) -> None:
    logged_in_client.post("/settings/providers/openai", data={"api_key": SECRET})
    with app.state.session_factory() as db:
        stored = db.scalars(select(LlmProvider.api_key_enc)).one()
    assert SECRET not in stored


def test_set_active_and_switch(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client, "anthropic", "k1", active=False)
    link_provider(logged_in_client, "gemini", "k2", active=False)
    assert _active(logged_in_client) == ACTIVE_PROVIDER_NONE
    response = logged_in_client.post("/settings/providers/active", data={"provider": "gemini"})
    assert response.status_code == 200
    assert page(response).text("providers-status") == ACTIVE_PROVIDER_CHANGED
    assert page(response).text("active-provider") == "Active provider: Gemini"
    logged_in_client.post("/settings/providers/active", data={"provider": "anthropic"})
    assert _active(logged_in_client) == "Active provider: Anthropic"


def test_set_active_for_unlinked_provider_is_422(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client, "anthropic", "k1")
    response = logged_in_client.post("/settings/providers/active", data={"provider": "openai"})
    assert response.status_code == 422
    assert page(response).text("error-provider") == "Link OpenAI before making it active"
    assert _active(logged_in_client) == "Active provider: Anthropic"


def test_delete_active_provider_clears_it(logged_in_client: TestClient, app: FastAPI) -> None:
    link_provider(logged_in_client, "anthropic", "k1")
    response = logged_in_client.post("/settings/providers/anthropic/delete")
    assert response.status_code == 200
    assert page(response).text("providers-status") == PROVIDER_REMOVED
    assert page(response).text("active-provider") == ACTIVE_PROVIDER_NONE
    assert _row_count(app) == 0


def test_delete_inactive_provider_keeps_the_active_one(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client, "anthropic", "k1")
    link_provider(logged_in_client, "openai", "k2", active=False)
    logged_in_client.post("/settings/providers/openai/delete")
    assert _active(logged_in_client) == "Active provider: Anthropic"


def test_delete_of_unlinked_provider_is_200(logged_in_client: TestClient) -> None:
    assert logged_in_client.post("/settings/providers/openai/delete").status_code == 200


def test_htmx_gets_the_partial_and_others_the_full_page(logged_in_client: TestClient) -> None:
    partial = logged_in_client.post(
        "/settings/providers/openai", data={"api_key": "k"}, headers={"HX-Request": "true"}
    )
    assert "<html" not in partial.text
    assert page(partial).has("active-provider")
    full = logged_in_client.post("/settings/providers/openai", data={"api_key": "k"})
    assert "<html" in full.text


def test_provider_sections_do_not_break_other_forms(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/settings/planning",
        data={"no_repeat_days": "x", "suggestion_count": "3", "staples": ""},
    )
    assert response.status_code == 422
    assert page(response).has("active-provider")


def test_app_uses_create_finder_without_an_override(tmp_path: Path) -> None:
    settings = Settings(secret_key=TEST_SECRET_KEY, data_dir=tmp_path / "data")
    assert create_app(settings).state.finder_factory is create_finder


def test_app_uses_the_overridden_finder_factory(
    app: FastAPI, logged_in_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    assert app.state.finder_factory is not create_finder
    logged_in_client.post("/settings/providers/openai/test", data={"api_key": "k", "model": "m1"})
    assert (fake_finder.provider, fake_finder.api_key, fake_finder.model) == ("openai", "k", "m1")


def test_overrides_default_has_no_factory() -> None:
    assert Overrides().finder_factory is None
