"""Change PRD 003, C2: a saved Mealie connection is a summary card with a confirmed Remove."""

from typing import Any

import pytest

from tests.acceptance.helpers import NO_RECIPE, page, post_plan, slots

KEY = "secret-wxyz"


def _save(client: Any, fake_mealie: Any) -> Any:
    fake_mealie.api_key = KEY
    return client.post("/settings/mealie", data={"base_url": fake_mealie.base_url, "api_key": KEY})


@pytest.mark.skip(reason="pending: F19 Mealie summary card")
def test_f19_saved_connection_is_a_card_without_inputs(authed_client, fake_mealie):
    """PRD C2: save `https://mealie.example.com` with a key ending `wxyz` → the section shows
    the URL, `••••wxyz` and "Remove", with no input fields."""
    _save(authed_client, fake_mealie)

    settings = page(authed_client.get("/settings"))

    assert settings.text("mealie-url") == "https://mealie.example.com"
    assert settings.text("mealie-key-mask") == "••••wxyz"
    assert settings.has("mealie-remove")
    assert settings.named("input", "base_url") == []
    assert KEY not in authed_client.get("/settings").text


@pytest.mark.skip(reason="pending: F19 Mealie summary card")
def test_f19_remove_asks_first_and_cancel_changes_nothing(authed_client, fake_mealie):
    """PRD C2: press Remove → "Remove this Mealie connection?"; Cancel → the card is
    unchanged."""
    _save(authed_client, fake_mealie)

    prompt = page(authed_client.get("/settings/mealie/remove"))

    assert "Remove this Mealie connection?" in prompt.text("mealie-remove-prompt")
    assert prompt.has("mealie-remove-confirm")
    assert prompt.has("mealie-remove-cancel")
    cancelled = page(authed_client.get("/settings/mealie"))
    assert cancelled.text("mealie-url") == "https://mealie.example.com"
    assert cancelled.text("mealie-key-mask") == "••••wxyz"


@pytest.mark.skip(reason="pending: F19 Mealie summary card")
def test_f19_confirmed_remove_returns_the_empty_form(authed_client, fake_mealie):
    """PRD C2: Remove, then confirm → the empty URL and key form returns, and the saved URL
    and key are deleted."""
    _save(authed_client, fake_mealie)

    response = authed_client.post("/settings/mealie/delete")

    assert response.status_code == 200
    settings = page(authed_client.get("/settings"))
    assert not settings.has("mealie-card")
    fields = settings.named("input", "base_url")
    assert fields
    assert all(not (field.attrs.get("value") or "") for field in fields)
    assert settings.named("input", "api_key")


@pytest.mark.skip(reason="pending: F19 Mealie summary card")
def test_f19_after_remove_plan_pages_behave_as_when_not_configured(authed_client, fake_mealie):
    """PRD C2: after Remove, the plan pages behave as they do today when Mealie isn't
    configured ("Connect Mealie in Settings first"), and no plan is created."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    _save(authed_client, fake_mealie)
    authed_client.post("/settings/mealie/delete")

    response = post_plan(authed_client)

    assert page(response).text("plan-status") == "Connect Mealie in Settings first"
    assert not slots(page(response))
    assert NO_RECIPE not in response.text


@pytest.mark.skip(reason="pending: F19 Mealie summary card")
def test_f19_invalid_key_keeps_the_form_and_saves_nothing(authed_client, fake_mealie):
    """PRD C2 / AT-001: an invalid key shows the error, nothing is saved, and the form (not a
    card) stays."""
    response = authed_client.post(
        "/settings/mealie", data={"base_url": fake_mealie.base_url, "api_key": "wrong-key"}
    )

    assert "Mealie rejected the API key (401)" in page(response).text("mealie-status")
    settings = page(authed_client.get("/settings"))
    assert not settings.has("mealie-card")
    assert settings.named("input", "base_url")
