"""PRD feature 7: import approval.

Setup used by every test: a one-recipe library, a two-dinner plan, so slot 2026-12-02 is empty and
the single web suggestion is proposed for it.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    Element,
    add_page,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    recipe_id,
    slot,
    suggestion_id,
    suggestions,
)

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"


def _propose(client: Any, fake_mealie: Any, fake_finder: Any) -> tuple[int, Element]:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"])
    add_page(fake_mealie, URL, "Chicken rice bowl", ["chicken", "rice"], servings=2)
    fake_finder.urls = [URL]
    link_provider(client)
    response = post_plan(client, start="2026-12-01", days=2, people=2)
    found = suggestions(page(response))
    assert len(found) == 1
    return plan_id(response), found[0]


@pytest.mark.skip(reason="pending: F07 import approval")
def test_f07_queued_suggestion_is_not_written_to_mealie(logged_in_client, fake_mealie, fake_finder):
    """PRD F07: a recipe is in the review queue → nothing about it has been written to
    Mealie. The queue shows title, site, URL, servings, ingredients and the slot."""
    _, suggestion = _propose(logged_in_client, fake_mealie, fake_finder)

    assert fake_mealie.writes == []
    assert len(fake_mealie.recipes) == 1
    assert suggestion.get("data-status") == "pending"
    assert suggestion.get("data-placement") in ("2026-12-01-dinner", "2026-12-02-dinner")
    assert URL in suggestion.text
    assert "Chicken rice bowl" in suggestion.text


@pytest.mark.skip(reason="pending: F07 import approval")
def test_f07_approving_imports_with_source_url_and_fills_the_slot(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD F07: approving a proposed recipe from bbcgoodfood.com → the recipe appears in Mealie
    with its original URL as the source, and the plan uses it in the slot it was proposed for."""
    created_plan, suggestion = _propose(logged_in_client, fake_mealie, fake_finder)
    placement = suggestion.get("data-placement")

    logged_in_client.post(f"/suggestions/{suggestion_id(suggestion)}/approve")

    imported = [recipe for recipe in fake_mealie.recipes if recipe.org_url == URL]
    assert len(imported) == 1
    doc = page(logged_in_client.get(f"/plans/{created_plan}"))
    day, meal = placement[:10], placement[11:]
    element = slot(doc, day, meal)
    assert kind(element) == "recipe"
    assert recipe_id(element) == imported[0].id


@pytest.mark.skip(reason="pending: F07 import approval")
def test_f07_denying_never_imports_and_never_proposes_again(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD F07: denying it → it is not in Mealie, the slot stays empty, and the same URL is
    never proposed again."""
    created_plan, suggestion = _propose(logged_in_client, fake_mealie, fake_finder)
    placement = suggestion.get("data-placement")

    logged_in_client.post(f"/suggestions/{suggestion_id(suggestion)}/deny")

    assert len(fake_mealie.recipes) == 1
    assert fake_mealie.writes == []
    doc = page(logged_in_client.get(f"/plans/{created_plan}"))
    assert kind(slot(doc, placement[:10], placement[11:])) == "empty"
    again = logged_in_client.post(f"/plans/{created_plan}/suggestions/find")
    assert [
        element for element in suggestions(page(again)) if element.get("data-status") == "pending"
    ] == []
    second_plan = post_plan(logged_in_client, start="2026-12-01", days=2, people=2)
    assert suggestions(page(second_plan)) == []
    assert len(fake_mealie.recipes) == 1


@pytest.mark.skip(reason="pending: F07 import approval")
def test_f07_cleared_denied_urls_can_be_proposed_again(logged_in_client, fake_mealie, fake_finder):
    """PRD F07: the user can clear denied URLs in settings."""
    _, suggestion = _propose(logged_in_client, fake_mealie, fake_finder)
    logged_in_client.post(f"/suggestions/{suggestion_id(suggestion)}/deny")

    logged_in_client.post("/settings/denied-urls/clear")

    again = post_plan(logged_in_client, start="2026-12-01", days=2, people=2)
    assert len(suggestions(page(again))) == 1
