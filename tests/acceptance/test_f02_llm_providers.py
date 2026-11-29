"""PRD feature 2: LLM provider accounts."""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan


def _library_and_page(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_valid_key_shows_valid(logged_in_client, fake_finder):
    """PRD F02: adding an Anthropic API key and pressing "Test" → "Valid"."""
    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-good-1234", "model": ""}
    )

    assert page(response).text("provider-anthropic-status") == "Valid"


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_invalid_key_is_rejected(logged_in_client, fake_finder):
    """PRD F02: an invalid key → "Anthropic rejected the API key"."""
    fake_finder.rejected_keys = {"sk-bad-0000"}

    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-bad-0000", "model": ""}
    )

    assert page(response).text("provider-anthropic-status") == "Anthropic rejected the API key"


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_saved_key_is_masked(logged_in_client, fake_finder):
    """PRD NFR: keys are never shown in full again after they are saved; only the last 4."""
    link_provider(logged_in_client, "anthropic", api_key="sk-secret-abcd")

    settings = logged_in_client.get("/settings")

    assert "sk-secret-abcd" not in settings.text
    assert "••••abcd" in settings.text


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_edited_model_is_used_for_searches(logged_in_client, fake_mealie, fake_finder):
    """PRD F02: changing the OpenAI model to `gpt-x` and saving → later web searches with
    OpenAI use `gpt-x`."""
    _library_and_page(fake_mealie, fake_finder)
    link_provider(logged_in_client, "openai", api_key="sk-openai-1111", model="gpt-x")

    post_plan(logged_in_client, days=2)

    assert fake_finder.calls
    assert fake_finder.calls[-1].provider == "openai"
    assert fake_finder.calls[-1].model == "gpt-x"


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_active_provider_is_the_one_used(logged_in_client, fake_mealie, fake_finder):
    """PRD F02: linking two providers and making Gemini active → web discovery uses Gemini."""
    _library_and_page(fake_mealie, fake_finder)
    link_provider(logged_in_client, "anthropic", api_key="sk-anthropic-1111", active=False)
    link_provider(logged_in_client, "gemini", api_key="gm-gemini-2222", active=True)

    post_plan(logged_in_client, days=2)

    assert fake_finder.calls[-1].provider == "gemini"
    settings = page(logged_in_client.get("/settings"))
    assert "gemini" in settings.text("active-provider").lower()


@pytest.mark.skip(reason="pending: F02 LLM providers")
def test_f02_no_provider_disables_discovery_but_not_planning(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD F02: with no provider linked, plan generation still works from the library. Web
    recipe discovery is turned off, and the UI says "Link an AI provider to find recipes on
    the web"."""
    _library_and_page(fake_mealie, fake_finder)

    response = post_plan(logged_in_client, days=2)

    assert response.status_code == 200
    doc = page(response)
    assert "Link an AI provider to find recipes on the web" in doc.text("ai-disabled-notice")
    assert fake_finder.calls == []
