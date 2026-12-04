"""Change PRD 008, C1: web suggestions skip dishes the library already has (adds to F06 and to
the suggestion target of run fixes C2).

Contract for the delivering task (ADR-020, ADR-023):
- ``fake_classifier.dish_name(title, name)`` scripts the dish name of a recipe or page title; the
  default name is the normalised title, so only equal or scripted titles match.
- Dish-name requests are logged in ``fake_classifier.requests`` with kind "dishes" and the titles
  as ``items``.
- ``fake_classifier.fail_dishes = True`` fails only the dish-name requests.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    suggestions,
)

NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."
FRIED_RICE = "https://www.seriouseats.com/easy-chicken-fried-rice"
LASAGNA = "https://www.simplyrecipes.com/classic-beef-lasagna"
EGG_RICE = "https://www.bbcgoodfood.com/recipes/egg-fried-rice"
OWNED = "https://www.bbcgoodfood.com/recipes/already-owned"
GOOD = [f"https://www.seriouseats.com/good-{name}" for name in ("one", "two", "three")]
EASY_TITLE = "Easy Chicken Fried Rice (15 minutes)"


def _titles(response: Any) -> set[str]:
    return {element.text for element in page(response).all("suggestion-title")}


def _dish_items(fake_classifier: Any, start: int = 0) -> list[str]:
    return [
        item
        for request in fake_classifier.requests[start:]
        if request.kind == "dishes"
        for item in request.items
    ]


def _easy_page(fake_mealie: Any, fake_classifier: Any) -> None:
    add_page(fake_mealie, FRIED_RICE, EASY_TITLE, ["chicken", "rice"])
    fake_classifier.dish_name(EASY_TITLE, "chicken fried rice")


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_the_same_dish_from_another_site_is_not_suggested(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1 example: the library holds "Chicken Fried Rice". The LLM returns a page titled
    "Easy Chicken Fried Rice (15 minutes)" from another site → it isn't suggested."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    _easy_page(fake_mealie, fake_classifier)
    fake_finder.urls = [FRIED_RICE]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []
    assert not page(response).has("classify-notice")
    assert EASY_TITLE in _dish_items(fake_classifier)


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_a_regional_spelling_is_the_same_dish(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1 example: the library holds "Lasagne". A page titled "Classic Beef Lasagna" → not
    suggested."""
    fake_mealie.add_recipe("Lasagne", ["pasta", "beef"])
    add_page(fake_mealie, LASAGNA, "Classic Beef Lasagna", ["pasta", "beef"])
    fake_classifier.dish_name("Classic Beef Lasagna", "lasagne")
    fake_finder.urls = [LASAGNA]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_a_different_dish_is_suggested(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1 example: the library holds "Chicken Fried Rice". A page titled "Egg Fried Rice" →
    suggested (a different dish)."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    add_page(fake_mealie, EGG_RICE, "Egg Fried Rice", ["egg", "rice"])
    fake_finder.urls = [EGG_RICE]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert _titles(response) == {"Egg Fried Rice"}
    assert "Chicken Fried Rice" in _dish_items(fake_classifier)


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_a_failed_dish_name_classification_leaves_url_matching_only(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1 example: dish-name classification fails → URL matching only, a page for a library
    dish may be suggested, and the plan shows the classification notice."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"], org_url=OWNED)
    add_page(fake_mealie, OWNED, "Owned page", ["chicken", "rice"])
    _easy_page(fake_mealie, fake_classifier)
    fake_finder.urls = [OWNED, FRIED_RICE]
    fake_classifier.fail_dishes = True
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert _titles(response) == {EASY_TITLE}
    assert page(response).text("classify-notice") == NOTICE


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_a_web_title_that_cannot_be_named_shows_the_notice(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: "If dish-name classification fails, the run carries on with URL matching only, and
    the plan shows the classification notice" — here the library is already named and only the
    web title fails."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    link_provider(logged_in_client)
    post_plan(logged_in_client, days=1)
    _easy_page(fake_mealie, fake_classifier)
    fake_finder.urls = [FRIED_RICE]
    fake_classifier.fail_dishes = True

    response = post_plan(logged_in_client, days=1)

    assert _titles(response) == {EASY_TITLE}
    assert page(response).text("classify-notice") == NOTICE


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_a_dropped_duplicate_counts_towards_the_target(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: "Dropped duplicates count as dropped for the suggestion target": target 3; one of
    the first 3 pages is a library dish → the app asks for 1 more."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    _easy_page(fake_mealie, fake_classifier)
    for index, url in enumerate(GOOD):
        add_page(fake_mealie, url, f"Good web recipe {index}", ["chicken", "rice"])
    fake_finder.replies = [[FRIED_RICE, GOOD[0], GOOD[1]], [GOOD[2]]]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert _titles(response) == {f"Good web recipe {index}" for index in range(3)}
    assert not page(response).has("discovery-status")
    assert [call.count for call in fake_finder.calls] == [3, 1]
    assert FRIED_RICE in fake_finder.calls[1].excluded_urls


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_library_dish_names_are_stored_and_redone_only_on_change(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C1: "It's classified once and stored with the other labels, like meal fit, and a recipe
    is reclassified only when it changes in Mealie.\""""
    rice = fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    fake_mealie.add_recipe("Lasagne", ["pasta", "beef"])
    link_provider(logged_in_client)

    post_plan(logged_in_client, days=2)
    assert sorted(_dish_items(fake_classifier)) == ["Chicken Fried Rice", "Lasagne"]
    before = len(fake_classifier.requests)

    post_plan(logged_in_client, days=2)
    assert len(fake_classifier.requests) == before

    fake_mealie.update_recipe(rice, servings=6)
    post_plan(logged_in_client, days=2)
    assert _dish_items(fake_classifier, before) == ["Chicken Fried Rice"]


@pytest.mark.skip(reason="pending: F54 same dish")
def test_f54_find_more_drops_a_library_dish(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: "A web recipe is also dropped when it's the same dish as a recipe already in the
    library" — also for pages found by Find more, against the stored names."""
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    link_provider(logged_in_client)
    planned = post_plan(logged_in_client, days=1)
    _easy_page(fake_mealie, fake_classifier)
    add_page(fake_mealie, EGG_RICE, "Egg Fried Rice", ["egg", "rice"])
    fake_finder.urls = [FRIED_RICE, EGG_RICE]

    response = logged_in_client.post(f"/plans/{plan_id(planned)}/suggestions/find")

    assert _titles(response) == {"Egg Fried Rice"}
