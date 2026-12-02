"""Change PRD 004, C2: the provider card shows the model and lets the user change it.

Routes (ADR-014): ``GET /settings/providers/<p>/model`` fetches the key's list again and shows the
dropdown with Save and Cancel; ``POST /settings/providers/<p>/model`` saves the choice;
``GET /settings/providers`` (Cancel) returns the card unchanged.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_with_model,
    model_info,
    model_options,
    page,
    post_plan,
    selected_model,
)

KEY = "sk-test-1234"


def _models() -> list[Any]:
    return [
        model_info("claude-sonnet-5-5", created=30),
        model_info("claude-haiku-5-5", created=20),
    ]


def _linked(client: Any, fake_finder: Any, model: str | None = "claude-haiku-5-5") -> None:
    fake_finder.models = _models()
    link_with_model(client, "anthropic", model, KEY)


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_the_card_shows_the_model_and_a_change_model_button(logged_in_client, fake_finder):
    """PRD C2: the card shows "Model: claude-haiku-5-5" and Change model, as well as the name and
    masked key."""
    _linked(logged_in_client, fake_finder)

    settings = page(logged_in_client.get("/settings"))

    assert settings.text("provider-model") == "Model: claude-haiku-5-5"
    assert settings.has("provider-change-model")
    assert settings.text("provider-key-mask") == "••••1234"
    assert settings.has("provider-remove")


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_change_model_shows_the_list_with_the_current_model_selected(
    logged_in_client, fake_finder
):
    """PRD C2: Change model fetches the list again with the stored key and shows the dropdown
    with the current model selected, plus Save and Cancel."""
    _linked(logged_in_client, fake_finder)
    fake_finder.models = [*_models(), model_info("claude-opus-5-5", created=40)]

    doc = page(logged_in_client.get("/settings/providers/anthropic/model"))

    assert [option.get("value") for option in model_options(doc)] == [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
    ]
    assert selected_model(doc) == "claude-haiku-5-5"
    assert doc.has("provider-model-save")
    assert doc.has("provider-model-cancel")


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_saving_a_new_model_updates_the_card_and_the_next_search_uses_it(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C2 example: choose `claude-sonnet-5-5`, Save → "Model: claude-sonnet-5-5", and the next
    web search uses it. The key is unchanged."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]
    _linked(logged_in_client, fake_finder)

    saved = logged_in_client.post(
        "/settings/providers/anthropic/model", data={"model": "claude-sonnet-5-5"}
    )
    post_plan(logged_in_client, days=2)

    assert page(saved).text("provider-model") == "Model: claude-sonnet-5-5"
    settings = page(logged_in_client.get("/settings"))
    assert settings.text("provider-model") == "Model: claude-sonnet-5-5"
    assert settings.text("provider-key-mask") == "••••1234"
    assert fake_finder.calls[-1].model == "claude-sonnet-5-5"


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_cancel_changes_nothing(logged_in_client, fake_finder):
    """PRD C2 example: Change model, then Cancel → the card still shows claude-haiku-5-5."""
    _linked(logged_in_client, fake_finder)
    logged_in_client.get("/settings/providers/anthropic/model")

    cancelled = page(logged_in_client.get("/settings/providers"))

    assert cancelled.text("provider-model") == "Model: claude-haiku-5-5"
    assert not cancelled.has("provider-model-select")


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_a_rejected_stored_key_shows_the_error_and_changes_nothing(
    logged_in_client, fake_finder
):
    """PRD C2 example: the stored key is now rejected when Change model fetches the list →
    "Anthropic rejected the API key"; the card and its stored model are unchanged."""
    _linked(logged_in_client, fake_finder)
    fake_finder.rejected_keys = {KEY}

    doc = page(logged_in_client.get("/settings/providers/anthropic/model"))

    assert doc.text("provider-anthropic-status") == "Anthropic rejected the API key"
    assert not doc.has("provider-model-select")
    assert doc.text("provider-model") == "Model: claude-haiku-5-5"
    assert doc.text("provider-key-mask") == "••••1234"


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_a_model_the_key_does_not_list_is_refused(logged_in_client, fake_finder):
    """ADR-014: saving a model not in the key's chat list is a 422 and the stored model stays."""
    _linked(logged_in_client, fake_finder)

    response = logged_in_client.post(
        "/settings/providers/anthropic/model", data={"model": "claude-made-up"}
    )

    assert response.status_code == 422
    settings = page(logged_in_client.get("/settings"))
    assert settings.text("provider-model") == "Model: claude-haiku-5-5"


@pytest.mark.skip(reason="pending: F30 change model")
def test_f30_a_provider_with_no_model_can_choose_one(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """Compatibility: "Model: none chosen" offers Choose model; choosing one turns web search and
    classification on and removes the plan page's model notice."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]
    _linked(logged_in_client, fake_finder, model=None)
    assert page(logged_in_client.get("/settings")).text("provider-model") == "Model: none chosen"

    form = page(logged_in_client.get("/settings/providers/anthropic/model"))
    logged_in_client.post(
        "/settings/providers/anthropic/model", data={"model": selected_model(form)}
    )
    response = post_plan(logged_in_client, days=2)

    assert selected_model(form) == "claude-haiku-5-5"
    settings = page(logged_in_client.get("/settings"))
    assert settings.text("provider-model") == "Model: claude-haiku-5-5"
    assert not page(response).has("model-notice")
    assert fake_finder.calls[-1].model == "claude-haiku-5-5"
