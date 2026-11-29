"""PRD feature 9: never invent recipes (web discovery)."""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    post_plan,
    requests_mentioning,
    suggestions,
)


def _setup(client: Any, fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"])
    link_provider(client)


@pytest.mark.skip(reason="pending: F09 never invent recipes (web)")
def test_f09_imported_recipe_has_its_fetched_source_url(logged_in_client, fake_mealie, fake_finder):
    """PRD F09: every imported recipe has an `orgURL` (its source URL) that the app fetched
    successfully."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken rice", ["chicken", "rice"])
    fake_finder.urls = [url]
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})

    post_plan(logged_in_client, days=2)

    imported = [recipe for recipe in fake_mealie.recipes if recipe.name != "Chicken stir-fry"]
    assert [recipe.org_url for recipe in imported] == [url]
    assert requests_mentioning(fake_mealie, url)


@pytest.mark.skip(reason="pending: F09 never invent recipes (web)")
def test_f09_reply_text_without_a_url_adds_nothing(logged_in_client, fake_mealie, fake_finder):
    """PRD F09: the mocked LLM's reply includes recipe text but no URL → nothing is added to
    the queue or to Mealie."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_finder.urls = []
    fake_finder.reply_text = "Here is a recipe: mix 2 cups rice with 300g chicken, fry 10 minutes."

    response = post_plan(logged_in_client, days=2)

    assert suggestions(page(response)) == []
    assert len(fake_mealie.recipes) == 1
    assert fake_mealie.writes == []
    assert "mix 2 cups rice" not in response.text


@pytest.mark.skip(reason="pending: F09 never invent recipes (web)")
def test_f09_failed_preview_drops_the_url(logged_in_client, fake_mealie, fake_finder):
    """PRD F09: the test-scrape preview of a URL fails → the URL is dropped. The app does not
    build a recipe from the LLM's description."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_finder.urls = ["https://www.bbcgoodfood.com/recipes/broken"]
    fake_finder.reply_text = "A lovely chicken and rice dish with garlic."
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})

    response = post_plan(logged_in_client, days=2)

    assert suggestions(page(response)) == []
    assert len(fake_mealie.recipes) == 1
    assert fake_mealie.writes == []
