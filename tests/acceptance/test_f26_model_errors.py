"""Change PRD 003, C7: Anthropic web search works, and model errors are clear.

Contract: the test app's preferred Anthropic list is ``("m1", "m2")`` (see test_f21).
``fake_finder.model_missing = True`` makes the next searches raise ``LlmModelNotFoundError``
the way a provider's 404 on the named model does.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan, slots, suggestions

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice"


def _library(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    add_page(fake_mealie, URL, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [URL]


@pytest.mark.skip(reason="pending: F26 model errors")
def test_f26_web_search_uses_the_chosen_model_and_returns_suggestions(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C7: a mocked Anthropic API that accepts the N1 model → web suggestions appear."""
    _library(fake_mealie, fake_finder)
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")

    response = post_plan(logged_in_client, days=3)

    assert fake_finder.calls[-1].provider == "anthropic"
    assert fake_finder.calls[-1].model == "m1"
    assert len(suggestions(page(response))) == 1


@pytest.mark.skip(reason="pending: F26 model errors")
def test_f26_missing_model_gives_a_clear_message_and_the_plan_still_shows(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C7: a mocked 404 → "Anthropic doesn't offer the model Mealie Manager uses (m1)",
    and the plan is still shown from the library."""
    _library(fake_mealie, fake_finder)
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")
    fake_finder.model_missing = True

    response = post_plan(logged_in_client, days=2)

    doc = page(response)
    assert response.status_code == 200
    expected = "Anthropic doesn't offer the model Mealie Manager uses (m1)"
    assert doc.text("discovery-status") == expected
    assert len(slots(doc)) == 2
    assert all(element.get("data-kind") == "recipe" for element in slots(doc).values())
    assert suggestions(doc) == []
