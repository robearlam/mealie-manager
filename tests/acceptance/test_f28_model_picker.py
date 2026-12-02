"""Change PRD 004, C1: "Check key" loads the key's own models into a Model dropdown.

Contract for the delivering task (ADR-014):
- ``fake_finder.models`` is the key's model list, a list of ``ModelInfo`` (build them with
  ``helpers.model_info``). Its default holds a few models with no "recommended family" name, so
  existing tests that link a provider keep getting a deterministic model.
- ``link_provider`` in helpers does a check, then saves with the selected model.
- Check key (``POST /settings/providers/<p>/test``) answers with the status line, the
  ``provider-model-select`` dropdown and ``provider-save`` (disabled until a check succeeded).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    check_key,
    link_with_model,
    model_info,
    model_options,
    page,
    post_plan,
    selected_model,
)

ACCEPTED = "Key accepted — choose a model"
KEY = "sk-good-1234"


def _anthropic_models() -> list[Any]:
    return [
        model_info("claude-haiku-4-5", created=10),
        model_info("claude-haiku-5-5", created=20),
        model_info("claude-sonnet-5-5", created=30),
        model_info("claude-opus-5-5", created=40),
    ]


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_add_form_has_no_model_field_and_save_is_disabled_before_a_check(logged_in_client):
    """PRD C1: before a check the add form has no model field, and Save is disabled."""
    settings = page(logged_in_client.get("/settings"))

    assert settings.has("provider-picker")
    assert settings.has("provider-check")
    assert settings.named("input", "model") == []
    assert settings.named("select", "model") == []
    assert not settings.has("provider-model-select")
    assert settings.one("provider-save").disabled


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_check_key_lists_the_models_newest_first_with_the_recommended_one_selected(
    logged_in_client, fake_finder
):
    """PRD C1 example: the key's models are opus, sonnet, haiku-5-5 and haiku-4-5 → "Key accepted
    — choose a model", the four newest first, `claude-haiku-5-5 (recommended)` selected, and Save
    is enabled."""
    fake_finder.models = _anthropic_models()

    doc = page(check_key(logged_in_client, "anthropic", KEY))

    assert doc.text("provider-anthropic-status") == ACCEPTED
    options = model_options(doc)
    assert [option.get("value") for option in options] == [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
        "claude-haiku-4-5",
    ]
    labelled = [option.text for option in options if "(recommended)" in option.text]
    assert labelled == ["claude-haiku-5-5 (recommended)"]
    assert selected_model(doc) == "claude-haiku-5-5"
    assert doc.one("provider-model-select").get("name") == "model"
    assert not doc.one("provider-save").disabled


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_check_key_keeps_the_typed_values_and_never_echoes_the_key(
    logged_in_client, fake_finder
):
    """PRD C1: the provider and key fields keep what was typed after a check. The HTMX response
    replaces only the status and model area: no key field, no form, and the key is not echoed."""
    fake_finder.models = _anthropic_models()

    response = check_key(logged_in_client, "anthropic", KEY)

    assert "<form" not in response.text
    assert page(response).named("input", "api_key") == []
    assert KEY not in response.text


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_choosing_another_model_and_saving_stores_and_uses_it(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1 example: choose `claude-sonnet-5-5` and Save → the card shows the model, and web
    search and classification use it."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]
    fake_finder.models = _anthropic_models()
    check_key(logged_in_client, "anthropic", KEY)

    link_with_model(logged_in_client, "anthropic", "claude-sonnet-5-5", KEY)
    post_plan(logged_in_client, days=2)

    settings = page(logged_in_client.get("/settings"))
    assert "claude-sonnet-5-5" in settings.text("provider-model")
    assert settings.text("provider-key-mask") == "••••1234"
    assert fake_finder.calls[-1].model == "claude-sonnet-5-5"
    assert {request.model for request in fake_classifier.requests} == {"claude-sonnet-5-5"}


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_a_rejected_key_shows_no_dropdown_and_save_stays_disabled(
    logged_in_client, fake_finder
):
    """PRD C1 example: a bad key → "Anthropic rejected the API key", no dropdown, Save disabled."""
    fake_finder.rejected_keys = {"sk-bad-0000"}

    doc = page(check_key(logged_in_client, "anthropic", "sk-bad-0000"))

    assert doc.text("provider-anthropic-status") == "Anthropic rejected the API key"
    assert not doc.has("provider-model-select")
    assert doc.one("provider-save").disabled


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_a_key_with_no_chat_models_shows_a_message_and_no_dropdown(
    logged_in_client, fake_finder
):
    """PRD C1 example: a key whose list has only embedding and audio models → "This OpenAI key
    can't use any chat models", no dropdown, Save disabled."""
    fake_finder.models = [
        model_info("text-embedding-3-large", created=10),
        model_info("gpt-6-audio", created=20),
    ]

    doc = page(check_key(logged_in_client, "openai", "sk-openai-5555"))

    assert doc.text("provider-openai-status") == "This OpenAI key can't use any chat models"
    assert not doc.has("provider-model-select")
    assert doc.one("provider-save").disabled


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_saving_a_model_the_key_does_not_list_is_refused_and_stores_nothing(
    logged_in_client, fake_finder
):
    """ADR-014: a Save whose model is not in the key's chat list is a 422 with `error-model`."""
    fake_finder.models = _anthropic_models()

    response = link_with_model(logged_in_client, "anthropic", "claude-made-up", KEY)

    assert response.status_code == 422
    assert page(response).has("error-model")
    settings = page(logged_in_client.get("/settings"))
    assert not settings.has("provider-card")
    assert settings.has("provider-picker")


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_saving_checks_the_key_first_and_a_rejected_key_is_not_stored(
    logged_in_client, fake_finder
):
    """Intake resolution: a save with no prior check still checks the key. A rejected key is not
    stored and shows "Anthropic rejected the API key"."""
    fake_finder.rejected_keys = {"sk-bad-0000"}

    response = link_with_model(logged_in_client, "anthropic", None, "sk-bad-0000")

    assert page(response).text("provider-anthropic-status") == "Anthropic rejected the API key"
    settings = page(logged_in_client.get("/settings"))
    assert not settings.has("provider-card")
    assert settings.has("provider-picker")


@pytest.mark.skip(reason="pending: F28 model picker")
def test_f28_a_provider_saved_with_no_model_has_ai_off_and_says_so(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """Compatibility: an accepted key saved with no model → "Model: none chosen" and Choose
    model on the card; web search and classification are off, and the plan page shows "Choose a
    model for Anthropic in Settings to find recipes on the web"."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]
    link_with_model(logged_in_client, "anthropic", None, KEY)

    settings = page(logged_in_client.get("/settings"))
    response = post_plan(logged_in_client, days=2)

    assert settings.text("provider-model") == "Model: none chosen"
    assert settings.has("provider-choose-model")
    assert not settings.has("provider-change-model")
    doc = page(response)
    expected = "Choose a model for Anthropic in Settings to find recipes on the web"
    assert expected in doc.text("model-notice")
    assert fake_finder.calls == []
    assert fake_classifier.requests == []
