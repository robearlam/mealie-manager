"""Change PRD 003, C4: only recipes that suit the meal fill a slot.

Contract for the delivering tasks:
- ``fake_mealie.add_recipe(name, ingredients, ..., tags=["Breakfast", ...])`` sets Mealie tags
  (and ``categories=[...]`` sets categories).
- ``fake_classifier`` (``FakeClassifier``) is wired into the app. ``fake_classifier.meal_fit(name,
  *meals)`` scripts a recipe's meals (no meals means "not a meal"); an unscripted recipe fits every
  meal. ``fake_classifier.requests`` logs each request.
"""

import re
from typing import Any

import pytest

from tests.acceptance.helpers import (
    NO_RECIPE,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    slot,
    slots,
)

OPTION = re.compile(r"^option-")


def _names(fake_mealie: Any, response: Any) -> set[str]:
    names_by_id = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    return {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    }


@pytest.mark.skip(reason="pending: F22 meal fit")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_f22_ai_not_a_meal_is_never_planned(
    logged_in_client, fake_mealie, fake_classifier, fake_finder, seed
):
    """PRD C4: with an AI provider linked whose classification says "Chocolate mousse" is not a
    meal and "Chicken stir-fry" suits lunch and dinner → a 3-dinner plan never contains
    Chocolate mousse."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_mealie.add_recipe("Fish pie", ["cod", "potato"])
    fake_mealie.add_recipe("Chocolate mousse", ["chocolate", "cream", "egg"])
    fake_classifier.meal_fit("Chocolate mousse")
    fake_classifier.meal_fit("Chicken stir-fry", "lunch", "dinner")
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=3, seed=seed)

    assert _names(fake_mealie, response) == {"Chicken stir-fry", "Beef stew", "Fish pie"}


@pytest.mark.skip(reason="pending: F22 meal fit")
@pytest.mark.parametrize("tag", ["Not a meal", "not a meal", "NOT A MEAL"])
def test_f22_not_a_meal_tag_works_without_ai(logged_in_client, fake_mealie, tag):
    """PRD C4: "Garlic sauce" tagged `Not a meal` in Mealie, no AI provider → it never appears
    in a plan (tags are case-insensitive)."""
    fake_mealie.add_recipe("Garlic sauce", ["garlic", "cream"], tags=[tag])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])

    response = post_plan(logged_in_client, days=3)

    assert _names(fake_mealie, response) == {"Chicken stir-fry", "Beef stew"}
    assert any(kind(element) == "empty" for element in slots(page(response)).values())


@pytest.mark.skip(reason="pending: F22 meal fit")
def test_f22_mealie_category_counts_like_a_tag(logged_in_client, fake_mealie):
    """PRD C4 (assumed): a Mealie category named `Not a meal` counts the same as the tag."""
    fake_mealie.add_recipe("Garlic sauce", ["garlic"], categories=["Not a meal"])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])

    response = post_plan(logged_in_client, days=2)

    assert _names(fake_mealie, response) == {"Chicken stir-fry"}


@pytest.mark.skip(reason="pending: F22 meal fit")
def test_f22_mealie_tag_beats_the_ai_classification(logged_in_client, fake_mealie, fake_classifier):
    """PRD C4: "Pancakes" is classified by the AI as dinner but tagged `Breakfast` in Mealie →
    it is only planned for breakfast."""
    fake_mealie.add_recipe("Pancakes", ["flour", "milk", "egg"], tags=["Breakfast"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.meal_fit("Pancakes", "dinner")
    fake_classifier.meal_fit("Beef stew", "dinner")
    link_provider(logged_in_client)

    dinner_only = post_plan(logged_in_client, days=1, meals=["dinner"])
    both = post_plan(logged_in_client, days=1, meals=["breakfast", "dinner"])

    assert _names(fake_mealie, dinner_only) == {"Beef stew"}
    doc = page(both)
    breakfast = slot(doc, "2026-12-01", "breakfast")
    dinner = slot(doc, "2026-12-01", "dinner")
    assert "Pancakes" in breakfast.text
    assert "Beef stew" in dinner.text


@pytest.mark.skip(reason="pending: F22 meal fit")
def test_f22_no_eligible_recipe_leaves_the_slot_empty(logged_in_client, fake_mealie):
    """PRD C4: a dinner-only plan where no eligible recipe fits dinner → the slots show "No
    recipe — find more or leave empty"."""
    fake_mealie.add_recipe("Pancakes", ["flour", "milk"], tags=["Breakfast"])
    fake_mealie.add_recipe("Lunch wrap", ["wrap", "chicken"], tags=["Lunch"])

    response = post_plan(logged_in_client, days=2)

    doc = page(response)
    assert all(kind(element) == "empty" for element in slots(doc).values())
    assert all(NO_RECIPE in element.text for element in slots(doc).values())


@pytest.mark.skip(reason="pending: F22 meal fit")
def test_f22_untagged_library_without_ai_is_unchanged(logged_in_client, fake_mealie):
    """PRD C4: with no AI provider and no such tags, every recipe fits every meal, as today."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])

    response = post_plan(logged_in_client, days=2, meals=["breakfast", "dinner"])

    assert all(kind(element) == "recipe" for element in slots(page(response)).values())


@pytest.mark.skip(reason="pending: F22 meal fit")
def test_f22_swap_options_follow_meal_fit(logged_in_client, fake_mealie, fake_classifier):
    """PRD N2 / C4: a recipe that is not a meal is not offered as a manual swap."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_mealie.add_recipe("Fish pie", ["cod", "potato"])
    brownies = fake_mealie.add_recipe("Brownies", ["chocolate", "flour"])
    fake_classifier.meal_fit("Brownies")
    link_provider(logged_in_client)
    created = post_plan(logged_in_client, days=1)
    href = page(created).one("swap-2026-12-01-dinner").get("href")

    options = page(logged_in_client.get(href))

    ids = {element.testid.removeprefix("option-") for element in options.matching(OPTION)}
    assert ids
    assert brownies.id not in ids
    assert plan_id(created)
