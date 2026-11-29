"""PRD feature 6: web recipe suggestions (the LLM and the web pages are mocked)."""

from datetime import date
from typing import Any

import pytest

from tests.acceptance.helpers import (
    NO_RECIPE,
    add_page,
    kind,
    link_provider,
    page,
    post_plan,
    requests_mentioning,
    set_planning,
    slot,
    suggestions,
)

URLS = [
    "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl",
    "https://www.seriouseats.com/chicken-pepper-skillet",
    "https://www.simplyrecipes.com/rice-and-peppers",
]


def _chicken_library(fake_mealie: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_valid_urls_become_suggestions(logged_in_client, fake_mealie, fake_finder):
    """PRD F06: the plan uses chicken, peppers and rice; the mocked LLM returns 3 URLs whose
    pages are valid recipes → 3 suggestions appear in the review queue, each with its title,
    site and ingredients."""
    _chicken_library(fake_mealie)
    for index, url in enumerate(URLS):
        add_page(fake_mealie, url, f"Web recipe {index}", ["chicken", "rice"])
    fake_finder.urls = list(URLS)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert len(suggestions(doc)) == 3
    assert {element.text for element in doc.all("suggestion-title")} == {
        "Web recipe 0",
        "Web recipe 1",
        "Web recipe 2",
    }
    assert {element.text for element in doc.all("suggestion-site")} == {
        "www.bbcgoodfood.com",
        "www.seriouseats.com",
        "www.simplyrecipes.com",
    }
    ingredients = doc.all("suggestion-ingredients")
    assert len(ingredients) == 3
    assert all("chicken" in element.text and "rice" in element.text for element in ingredients)


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_unparseable_url_is_dropped(logged_in_client, fake_mealie, fake_finder):
    """PRD F06: the mocked LLM returns https://example.com/about, a page with no recipe
    (Mealie can't parse it) → that URL is dropped and is not shown."""
    _chicken_library(fake_mealie)
    fake_finder.urls = ["https://example.com/about"]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []
    assert "example.com/about" not in response.text


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_denied_domain_is_dropped_before_fetching(logged_in_client, fake_mealie, fake_finder):
    """PRD F06: the mocked LLM returns https://www.allrecipes.com/recipe/1 while
    `allrecipes.com` is denied → it is dropped before it is fetched."""
    _chicken_library(fake_mealie)
    url = "https://www.allrecipes.com/recipe/1"
    add_page(fake_mealie, url, "Allrecipes dish", ["chicken", "rice"])
    fake_finder.urls = [url]
    link_provider(logged_in_client)
    logged_in_client.post("/settings/sites", data={"domain": "allrecipes.com", "rule": "deny"})

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []
    assert requests_mentioning(fake_mealie, "allrecipes.com") == []


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_empty_slots_are_offered_web_recipes(logged_in_client, fake_mealie, fake_finder):
    """PRD F06: a library of 2 recipes and a 4-dinner plan with no leftovers → the 2 empty
    slots are filled from web suggestions. If none are approved, those slots show "No recipe —
    find more or leave empty"."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers"])
    add_page(fake_mealie, URLS[0], "Web one", ["chicken", "rice"])
    add_page(fake_mealie, URLS[1], "Web two", ["chicken", "peppers"])
    fake_finder.urls = [URLS[0], URLS[1]]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, start="2026-12-01", days=4, people=2)

    doc = page(response)
    empties = [
        element for day in range(1, 5) if kind(element := slot(doc, f"2026-12-0{day}")) == "empty"
    ]
    assert len(empties) == 2
    assert all(NO_RECIPE in element.text for element in empties)
    placements = {element.get("data-placement") for element in suggestions(doc)}
    assert placements == {element.testid.removeprefix("slot-") for element in empties}


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_suggestion_count_zero_turns_suggestions_off(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD F06: setting the count to 0 turns off suggestions for slots the library can
    already fill."""
    _chicken_library(fake_mealie)
    add_page(fake_mealie, URLS[0], "Web one", ["chicken", "rice"])
    fake_finder.urls = [URLS[0]]
    link_provider(logged_in_client)
    set_planning(logged_in_client, suggestion_count=0)

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []


@pytest.mark.skip(reason="pending: F06 web suggestions")
def test_f06_url_of_a_recently_planned_recipe_is_dropped(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD F06/F12: a web suggestion whose URL matches a recipe already in Mealie (same
    orgURL) follows the no-repeat rule."""
    recent = fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"], org_url=URLS[0])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_mealplan(date(2026, 11, 28), recipe=recent)
    add_page(fake_mealie, URLS[0], "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [URLS[0]]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, start="2026-12-01", days=1)

    assert suggestions(page(response)) == []
