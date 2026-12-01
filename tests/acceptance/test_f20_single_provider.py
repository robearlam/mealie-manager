"""Change PRD 003, C3: one AI provider at a time, chosen from a list, with no model field.

Replaces AT-009's removed examples (edited model, active provider).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan


def _library_and_page(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]


@pytest.mark.skip(reason="pending: F20 single AI provider")
def test_f20_add_form_offers_a_picker_and_no_model_field(logged_in_client):
    """PRD C3: the AI section shows one "Add AI provider" form: a provider picker (Anthropic,
    OpenAI, Google Gemini) and an API key field, with no model field."""
    settings = page(logged_in_client.get("/settings"))

    assert settings.has("provider-picker")
    assert not settings.has("provider-card")
    assert settings.named("input", "model") == []
    assert settings.named("select", "model") == []
    assert "Make active" not in settings.html
    assert not settings.has("active-provider")


@pytest.mark.skip(reason="pending: F20 single AI provider")
def test_f20_saved_provider_is_a_card_and_no_other_can_be_added(logged_in_client, fake_finder):
    """PRD C3: pick Anthropic, enter a key ending `1234`, Save → card "Anthropic · ••••1234 ·
    Remove", and there is no form to add OpenAI."""
    logged_in_client.post("/settings/providers/anthropic", data={"api_key": "sk-test-1234"})

    settings = page(logged_in_client.get("/settings"))

    assert settings.text("provider-name") == "Anthropic"
    assert settings.text("provider-key-mask") == "••••1234"
    assert settings.has("provider-remove")
    assert not settings.has("provider-picker")
    refused = logged_in_client.post("/settings/providers/openai", data={"api_key": "sk-other-9999"})
    assert refused.status_code in (200, 422)
    after = page(logged_in_client.get("/settings"))
    assert after.text("provider-name") == "Anthropic"
    assert "••••9999" not in after.html


@pytest.mark.skip(reason="pending: F20 single AI provider")
def test_f20_remove_cancel_keeps_the_card(logged_in_client, fake_finder):
    """PRD C3: press Remove → "Remove Anthropic?" with Remove and Cancel; Cancel → the card is
    unchanged."""
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")

    prompt = page(logged_in_client.get("/settings/providers/anthropic/remove"))

    assert "Remove Anthropic?" in prompt.text("provider-remove-prompt")
    assert prompt.has("provider-remove-confirm")
    assert prompt.has("provider-remove-cancel")
    cancelled = page(logged_in_client.get("/settings/providers"))
    assert cancelled.text("provider-name") == "Anthropic"
    assert cancelled.text("provider-key-mask") == "••••1234"


@pytest.mark.skip(reason="pending: F20 single AI provider")
def test_f20_confirmed_remove_returns_the_add_form_and_the_notice(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3: Remove, then confirm → the add form returns, and the plan page shows "Link an AI
    provider to find recipes on the web"."""
    _library_and_page(fake_mealie, fake_finder)
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")

    logged_in_client.post("/settings/providers/anthropic/delete")

    settings = page(logged_in_client.get("/settings"))
    assert settings.has("provider-picker")
    assert not settings.has("provider-card")
    response = post_plan(logged_in_client, days=2)
    doc = page(response)
    assert "Link an AI provider to find recipes on the web" in doc.text("ai-disabled-notice")
    assert fake_finder.calls == []


@pytest.mark.skip(reason="pending: F20 single AI provider")
def test_f20_the_linked_provider_is_the_one_used(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C3: with Gemini linked, web discovery and classification use Gemini."""
    _library_and_page(fake_mealie, fake_finder)
    link_provider(logged_in_client, "gemini", api_key="gm-gemini-2222")

    post_plan(logged_in_client, days=2)

    assert fake_finder.calls[-1].provider == "gemini"
    assert fake_classifier.requests
    assert {request.provider for request in fake_classifier.requests} == {"gemini"}
    settings = page(logged_in_client.get("/settings"))
    assert "Gemini" in settings.text("provider-name")
