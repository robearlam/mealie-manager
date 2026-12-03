"""Change PRD 007, C1: web suggestions skip dishes the library already has.

Contract for the delivering task (ADR-020):
- ``fake_classifier.dish_name(title, name)`` scripts the dish name of a title; any other title's
  dish name is the normalised title itself.
- ``fake_classifier.dish_requests`` lists one tuple of titles per dish-name request.
- ``fake_classifier.fail_dish_names`` makes only the dish-name requests fail.
- Each ``fake_finder.calls`` entry carries ``dish_names``.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    post_plan,
    suggestions,
)

WEB = "https://www.seriouseats.com/web-dish"
OTHER = "https://www.seriouseats.com/other-dish"
OWNED = "https://www.bbcgoodfood.com/recipes/already-owned"
NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."


def _suggest(
    client: Any, fake_mealie: Any, fake_finder: Any, library: str, title: str
) -> list[Any]:
    """One library recipe, one web page titled ``title``: the cards of a one-dinner plan."""
    fake_mealie.add_recipe(library, ["chicken", "rice"])
    add_page(fake_mealie, WEB, title, ["chicken", "rice"])
    fake_finder.urls = [WEB]
    link_provider(client)
    return suggestions(page(post_plan(client, days=1)))


def _times_named(fake_classifier: Any, title: str) -> int:
    return sum(request.count(title) for request in fake_classifier.dish_requests)


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_longer_title_for_a_library_dish_is_not_suggested(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: the library holds "Chicken Fried Rice". The LLM returns a page titled "Easy Chicken
    Fried Rice (15 minutes)" from another site → it isn't suggested."""
    title = "Easy Chicken Fried Rice (15 minutes)"
    fake_classifier.dish_name(title, "chicken fried rice")

    found = _suggest(logged_in_client, fake_mealie, fake_finder, "Chicken Fried Rice", title)

    assert found == []
    assert fake_mealie.writes == []


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_regional_spelling_of_a_library_dish_is_not_suggested(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: the library holds "Lasagne". A page titled "Classic Beef Lasagna" → not
    suggested."""
    fake_classifier.dish_name("Classic Beef Lasagna", "lasagne")

    found = _suggest(logged_in_client, fake_mealie, fake_finder, "Lasagne", "Classic Beef Lasagna")

    assert found == []


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_different_dish_is_suggested(logged_in_client, fake_mealie, fake_finder):
    """PRD C1: the library holds "Chicken Fried Rice". A page titled "Egg Fried Rice" →
    suggested."""
    found = _suggest(
        logged_in_client, fake_mealie, fake_finder, "Chicken Fried Rice", "Egg Fried Rice"
    )

    assert len(found) == 1
    assert "Egg Fried Rice" in found[0].text


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_the_search_lists_the_library_dish_names(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: the web-search request also lists the library's dish names."""
    fake_mealie.add_recipe("Grandma's Lasagne", ["beef", "pasta"])
    fake_classifier.dish_name("Grandma's Lasagne", "lasagne")
    link_provider(logged_in_client)

    post_plan(logged_in_client, days=1)

    assert "lasagne" in fake_finder.calls[0].dish_names


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_dropped_duplicate_is_asked_for_again(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: dropped duplicates count as dropped for the suggestion target: the app asks again
    for the shortfall."""
    fake_mealie.add_recipe("Lasagne", ["beef", "pasta"])
    fake_classifier.dish_name("Classic Beef Lasagna", "lasagne")
    add_page(fake_mealie, WEB, "Classic Beef Lasagna", ["beef", "pasta"])
    good = [f"https://www.seriouseats.com/good-{name}" for name in ("one", "two", "three")]
    for index, url in enumerate(good):
        add_page(fake_mealie, url, f"Good web recipe {index}", ["beef", "pasta"])
    fake_finder.replies = [[WEB, good[0], good[1]], [good[2]]]
    link_provider(logged_in_client)

    doc = page(post_plan(logged_in_client, days=1))

    assert len(suggestions(doc)) == 3
    assert [call.count for call in fake_finder.calls] == [3, 1]
    assert WEB in fake_finder.calls[1].excluded_urls


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_duplicate_from_an_allowed_site_is_not_imported(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: a web recipe is also dropped when it's the same dish as a recipe already in the
    library (intake: before any allow-listed import)."""
    logged_in_client.post("/settings/sites", data={"domain": "seriouseats.com", "rule": "allow"})
    fake_classifier.dish_name("Classic Beef Lasagna", "lasagne")

    found = _suggest(logged_in_client, fake_mealie, fake_finder, "Lasagne", "Classic Beef Lasagna")

    assert found == []
    assert fake_mealie.writes == []
    assert len(fake_mealie.recipes) == 1


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_a_library_recipe_is_named_once_and_again_only_when_changed(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C1: each library recipe's dish name is classified once and stored, and a recipe is
    reclassified only when it changes in Mealie."""
    lasagne = fake_mealie.add_recipe("Lasagne", ["beef", "pasta"])
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    link_provider(logged_in_client)

    post_plan(logged_in_client, days=1)
    post_plan(logged_in_client, days=1)

    assert _times_named(fake_classifier, "Lasagne") == 1
    assert _times_named(fake_classifier, "Chicken Fried Rice") == 1

    fake_mealie.update_recipe(lasagne, ingredients=["beef", "pasta", "cheese"])
    post_plan(logged_in_client, days=1)

    assert _times_named(fake_classifier, "Lasagne") == 2
    assert _times_named(fake_classifier, "Chicken Fried Rice") == 1


@pytest.mark.skip(reason="pending: F50 same dish")
def test_f50_when_naming_fails_only_urls_are_matched_and_the_notice_shows(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: if dish-name classification fails, the run carries on with URL matching only, and
    the plan shows the classification notice."""
    fake_classifier.fail_dish_names = True
    fake_classifier.dish_name("Classic Beef Lasagna", "lasagne")
    fake_mealie.add_recipe("Lasagne", ["beef", "pasta"], org_url=OWNED)
    add_page(fake_mealie, OWNED, "Owned page", ["beef", "pasta"])
    add_page(fake_mealie, OTHER, "Classic Beef Lasagna", ["beef", "pasta"])
    fake_finder.urls = [OWNED, OTHER]
    link_provider(logged_in_client)

    doc = page(post_plan(logged_in_client, days=1))

    (card,) = suggestions(doc)
    assert OTHER in card.text
    assert doc.text("classify-notice") == NOTICE
