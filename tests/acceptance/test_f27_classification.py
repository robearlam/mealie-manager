"""Change PRD 003, N2 and C8: AI classification of recipes and ingredients.

Contract: ``fake_classifier`` (``FakeClassifier``) is wired into the app. It logs ``requests``
(each with ``.kind`` of "recipes" or "ingredients", ``.items`` (recipe names or ingredient keys),
``.provider`` and ``.model``), and offers ``meal_fit(name, *meals)``, ``label(substring, canonical,
perishable)``, ``fail = True`` (every request raises a provider error) and ``hostile = True`` (each
reply also carries recipe text and extra fields that must never be stored; the text is
``hostile_text``, a unique string).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    kind,
    link_provider,
    page,
    post_plan,
    slots,
    suggestions,
)

URL = "https://www.bbcgoodfood.com/recipes/web-brownies"
NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."


def _recipe_requests(fake_classifier: Any) -> list[Any]:
    return [r for r in fake_classifier.requests if r.kind == "recipes"]


def _ingredient_requests(fake_classifier: Any) -> list[Any]:
    return [r for r in fake_classifier.requests if r.kind == "ingredients"]


def _ten_recipes(fake_mealie: Any) -> None:
    for index in range(10):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}", "rice"])


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_ten_recipes_one_request_then_cached(logged_in_client, fake_mealie, fake_classifier):
    """PRD N2: a library of 10 recipes, none classified, provider linked → one classification
    request covers all 10, and a second Generate makes no classification request."""
    _ten_recipes(fake_mealie)
    link_provider(logged_in_client)

    post_plan(logged_in_client, days=3)

    assert len(_recipe_requests(fake_classifier)) == 1
    assert len(_recipe_requests(fake_classifier)[0].items) == 10
    requests_after_first = len(fake_classifier.requests)

    post_plan(logged_in_client, days=3)

    assert len(fake_classifier.requests) == requests_after_first


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_ingredient_keys_are_classified_once(logged_in_client, fake_mealie, fake_classifier):
    """PRD N2: ingredient keys not seen before are classified in one batch, and keys already
    classified are not requested again."""
    _ten_recipes(fake_mealie)
    link_provider(logged_in_client)

    post_plan(logged_in_client, days=3)
    first = _ingredient_requests(fake_classifier)
    fake_mealie.add_recipe("Recipe new", ["rice", "new ingredient"])
    post_plan(logged_in_client, days=3)

    assert len(first) == 1
    assert "rice" in first[0].items
    later = _ingredient_requests(fake_classifier)[len(first) :]
    assert [item for request in later for item in request.items] == ["new ingredient"]


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_an_edited_recipe_is_reclassified_alone(logged_in_client, fake_mealie, fake_classifier):
    """PRD N2: "Chicken stir-fry" is edited in Mealie (its updated time changes) → the next
    Generate re-classifies only that recipe."""
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    link_provider(logged_in_client)
    post_plan(logged_in_client, days=2)
    before = len(_recipe_requests(fake_classifier))

    fake_mealie.update_recipe(stir_fry, servings=6)
    post_plan(logged_in_client, days=2)

    later = _recipe_requests(fake_classifier)[before:]
    assert [request.items for request in later] == [("Chicken stir-fry",)]


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_a_failed_classification_still_gives_a_plan(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N2: the mocked classifier returns an error → the plan is generated from all recipes,
    and "Couldn't classify some recipes with Anthropic; they can fill any meal for now." is
    shown."""
    _ten_recipes(fake_mealie)
    link_provider(logged_in_client)
    fake_classifier.fail = True

    response = post_plan(logged_in_client, days=3)

    doc = page(response)
    assert response.status_code == 200
    assert doc.text("classify-notice") == NOTICE
    assert len(slots(doc)) == 3
    assert all(kind(element) == "recipe" for element in slots(doc).values())


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_no_failure_shows_no_notice_and_no_provider_makes_no_requests(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N2: classification runs only when a provider is linked, and a successful run shows
    no notice."""
    _ten_recipes(fake_mealie)

    unlinked = post_plan(logged_in_client, days=3)
    assert fake_classifier.requests == []
    assert not page(unlinked).has("classify-notice")

    link_provider(logged_in_client)
    linked = post_plan(logged_in_client, days=3)
    assert fake_classifier.requests
    assert not page(linked).has("classify-notice")


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_a_not_a_meal_recipe_is_never_planned(logged_in_client, fake_mealie, fake_classifier):
    """PRD N2: the mocked classifier says "Brownies" is not a meal → Brownies is never planned
    (and is not offered as a manual swap, see AT-023)."""
    fake_mealie.add_recipe("Brownies", ["chocolate", "flour"])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.meal_fit("Brownies")
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=3)

    assert "Brownies" not in " ".join(element.text for element in slots(page(response)).values())
    planned = [e for e in slots(page(response)).values() if kind(e) == "recipe"]
    assert len(planned) == 2


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_a_web_suggestion_that_is_not_a_meal_is_dropped(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD N2: web suggestions are classified from their test-scrape data before placement.
    One classified as not a meal is dropped."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Web brownies", ["chocolate", "flour"])
    fake_finder.urls = [URL]
    fake_classifier.meal_fit("Web brownies")
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2)

    assert suggestions(page(response)) == []


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_a_web_suggestion_that_fits_no_planned_meal_is_dropped(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD N2: a suggestion that fits none of the plan's meals is dropped; one that fits is
    kept."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Web pancakes", ["flour", "milk"])
    fake_finder.urls = [URL]
    fake_classifier.meal_fit("Web pancakes", "breakfast")
    link_provider(logged_in_client)

    dinners = post_plan(logged_in_client, days=2, meals=["dinner"])
    breakfasts = post_plan(logged_in_client, days=2, meals=["breakfast"])

    assert suggestions(page(dinners)) == []
    assert len(suggestions(page(breakfasts))) == 1


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_reply_text_besides_labels_is_never_stored(
    app, logged_in_client, fake_mealie, fake_classifier
):
    """PRD N2 and C8: the mocked classifier's reply includes recipe text besides the labels →
    only the labels are stored (and the text is never shown)."""
    from sqlalchemy import text

    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.hostile = True
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2)

    needle = fake_classifier.hostile_text
    assert needle
    assert needle not in response.text
    assert needle not in logged_in_client.get("/settings").text
    with app.state.session_factory() as session:
        tables = [
            row[0]
            for row in session.execute(text("select name from sqlite_master where type = 'table'"))
        ]
        stored = " ".join(
            str(row)
            for table in tables
            for row in session.execute(text(f'select * from "{table}"'))  # noqa: S608
        )
    assert needle not in stored
    assert "recipe_classifications" in tables
    assert "ingredient_classifications" in tables


@pytest.mark.skip(reason="pending: F27 classification")
def test_f27_cache_survives_removing_the_provider_but_is_unused(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N2: removing the provider keeps the cached classifications, but they are not used
    until a provider is linked again. "Brownies" is a meal again while unlinked, and is not
    reclassified (no new request) when the provider is linked back."""
    fake_mealie.add_recipe("Brownies", ["chocolate", "flour"])
    fake_classifier.meal_fit("Brownies")
    link_provider(logged_in_client)
    post_plan(logged_in_client, days=1)
    requested = len(fake_classifier.requests)

    logged_in_client.post("/settings/providers/anthropic/delete")
    unlinked = post_plan(logged_in_client, days=1)
    link_provider(logged_in_client)
    relinked = post_plan(logged_in_client, days=1)

    assert any(kind(e) == "recipe" for e in slots(page(unlinked)).values())
    assert all(kind(e) == "empty" for e in slots(page(relinked)).values())
    assert len(fake_classifier.requests) == requested
