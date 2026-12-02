"""Change PRD 004, C3: a model that can't do the job gets a message that says to choose another.

Contract for the delivering task: ``fake_finder.missing_models`` and ``fake_finder.rejected_models``
are sets of model ids. A web search or classification request naming a model in the first set
fails like a provider 404; a model in the second fails like a provider 400. ``fake_finder.models``
is the key's list (see test_f28).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    kind,
    link_with_model,
    model_info,
    page,
    post_plan,
    slots,
    suggestions,
)

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice"


def _library(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    add_page(fake_mealie, URL, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [URL]


def _plan_still_shows(response: Any) -> None:
    doc = page(response)
    assert response.status_code == 200
    assert len(slots(doc)) == 2
    assert all(kind(element) == "recipe" for element in slots(doc).values())
    assert suggestions(doc) == []


@pytest.mark.skip(reason="pending: F31 model errors")
def test_f31_a_missing_model_says_to_choose_another_and_the_plan_still_shows(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3 example: a mocked Anthropic answering 404 for `claude-haiku-4-5` → "Anthropic no
    longer offers claude-haiku-4-5. Choose another model in Settings.", and the plan is shown."""
    _library(fake_mealie, fake_finder)
    fake_finder.models = [model_info("claude-haiku-4-5", created=10)]
    link_with_model(logged_in_client, "anthropic", "claude-haiku-4-5")
    fake_finder.missing_models = {"claude-haiku-4-5"}

    response = post_plan(logged_in_client, days=2)

    expected = "Anthropic no longer offers claude-haiku-4-5. Choose another model in Settings."
    assert page(response).text("discovery-status") == expected
    _plan_still_shows(response)


@pytest.mark.skip(reason="pending: F31 model errors")
def test_f31_a_model_the_provider_rejects_says_it_cannot_search_the_web(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3 example: a mocked OpenAI answering 400 to a web-search request → "gpt-x can't be
    used to search the web. Choose another model in Settings.", and the plan is shown."""
    _library(fake_mealie, fake_finder)
    fake_finder.models = [model_info("gpt-x", created=10)]
    link_with_model(logged_in_client, "openai", "gpt-x", "sk-openai-5555")
    fake_finder.rejected_models = {"gpt-x"}

    response = post_plan(logged_in_client, days=2)

    expected = "gpt-x can't be used to search the web. Choose another model in Settings."
    assert page(response).text("discovery-status") == expected
    _plan_still_shows(response)


@pytest.mark.skip(reason="pending: F31 model errors")
def test_f31_a_model_the_provider_rejects_for_classification_does_not_block_the_plan(
    logged_in_client, fake_mealie, fake_finder
):
    """ADR-014: a 400 on a classification request is a provider error like any other. The plan
    is still produced from the library."""
    _library(fake_mealie, fake_finder)
    fake_finder.models = [model_info("gpt-x", created=10)]
    link_with_model(logged_in_client, "openai", "gpt-x", "sk-openai-5555")
    fake_finder.rejected_models = {"gpt-x"}

    response = post_plan(logged_in_client, days=2)

    assert response.status_code == 200
    assert len(slots(page(response))) == 2
