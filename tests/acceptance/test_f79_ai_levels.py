"""Change PRD 014, C3 and N1: recipe classification also gives levels.

Contract (testing standard): ``fake_classifier.levels(name, calorie=None, protein=None,
cost=None)`` scripts the raw words; an unscripted level is left out of the reply.
"""

from typing import Any

import pytest
from sqlalchemy import text

from tests.acceptance.helpers import link_provider, page, plan_id
from tests.acceptance.preference_helpers import (
    ALL_PREFERENCES,
    HIGH_CAL,
    LOWER_CALORIE,
    LOWER_COST,
    chips,
    make_plan,
    planned,
    slot_chips,
)

NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."
ALL_LOW = {
    "calorie": "Low calorie (est.)",
    "protein": "High protein (est.)",
    "cost": "Low cost (est.)",
}


def _salad(fake_mealie: Any, fake_classifier: Any, **figures: str) -> Any:
    fake_classifier.levels("Chicken salad", calorie="low", protein="high", cost="low")
    return fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"], **figures)


def _classified(fake_classifier: Any, since: int = 0) -> list[str]:
    return [
        item
        for request in fake_classifier.requests[since:]
        if request.kind == "recipes"
        for item in request.items
    ]


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_levels_from_the_ai_are_marked_as_estimates(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N1 and N2: without nutrition figures the AI's levels are used and end with
    ` (est.)`, for example `Low cost (est.)`."""
    _salad(fake_mealie, fake_classifier)
    link_provider(logged_in_client)

    response = make_plan(logged_in_client, preferences=ALL_PREFERENCES)

    assert slot_chips(response) == ALL_LOW


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_figure_from_mealie_wins_over_the_ai(logged_in_client, fake_mealie, fake_classifier):
    """PRD N1: Mealie says calories `700` and the AI says low → the level is high."""
    _salad(fake_mealie, fake_classifier, calories="700")
    link_provider(logged_in_client)

    response = make_plan(logged_in_client, preferences=ALL_PREFERENCES)

    assert slot_chips(response) == {**ALL_LOW, "calorie": "High calorie"}


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_value_with_no_number_falls_back_to_the_ai(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N1: calories `n/a` and no protein value, provider linked, the AI says calorie medium
    and protein low → both levels are used and marked as estimates."""
    fake_classifier.levels("Chicken salad", calorie="medium", protein="low")
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"], calories="n/a")
    link_provider(logged_in_client)

    response = make_plan(logged_in_client, preferences=ALL_PREFERENCES)

    assert slot_chips(response) == {
        "calorie": "Medium calorie (est.)",
        "protein": "Low protein (est.)",
    }


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_wrong_word_is_not_known_and_the_rest_is_kept(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C3: the AI answers `"calorie": "very low"` → that calorie level is not known; its
    protein and cost levels and its meal fit are stored."""
    fake_mealie.add_recipe("Porridge", ["oats", "milk"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.meal_fit("Porridge", "breakfast")
    fake_classifier.meal_fit("Beef stew", "dinner")
    fake_classifier.levels("Porridge", calorie="very low", protein="medium", cost="low")
    link_provider(logged_in_client)

    dinner = make_plan(logged_in_client, preferences=ALL_PREFERENCES)
    breakfast = make_plan(logged_in_client, meals=["breakfast"], preferences=ALL_PREFERENCES)

    assert planned(fake_mealie, dinner) == ["Beef stew"]
    assert planned(fake_mealie, breakfast) == ["Porridge"]
    assert slot_chips(breakfast, meal="breakfast") == {
        "protein": "Medium protein (est.)",
        "cost": "Low cost (est.)",
    }


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_library_classified_before_is_classified_once_for_levels(
    app, logged_in_client, fake_mealie, fake_classifier
):
    """PRD C3: a library of 40 recipes classified before this change → the next plan run
    classifies all 40 once for levels; the run after that classifies none."""
    for index in range(40):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}", "rice"])
    link_provider(logged_in_client)
    make_plan(logged_in_client)
    with app.state.session_factory() as session:
        session.execute(text("delete from recipe_ai_levels"))
        session.commit()
    upgraded = len(fake_classifier.requests)

    make_plan(logged_in_client, seed=2)
    again = _classified(fake_classifier, upgraded)
    after = len(fake_classifier.requests)
    make_plan(logged_in_client, seed=3)

    assert sorted(again) == sorted(recipe.name for recipe in fake_mealie.recipes)
    assert _classified(fake_classifier, after) == []


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_changed_recipe_is_given_new_levels(logged_in_client, fake_mealie, fake_classifier):
    """PRD C3: levels are cached, and done again only when the recipe changes in Mealie."""
    salad = _salad(fake_mealie, fake_classifier)
    link_provider(logged_in_client)
    make_plan(logged_in_client, preferences=[LOWER_COST])
    before = len(fake_classifier.requests)
    fake_classifier.levels("Chicken salad", calorie="low", protein="high", cost="high")

    cached = make_plan(logged_in_client, preferences=[LOWER_COST], seed=2)
    fake_mealie.update_recipe(salad, servings=6)
    changed = make_plan(logged_in_client, preferences=[LOWER_COST], seed=3)

    assert slot_chips(cached) == {"cost": "Low cost (est.)"}
    assert slot_chips(changed) == {"cost": "High cost (est.)"}
    assert _classified(fake_classifier, before) == ["Chicken salad"]


@pytest.mark.skip(reason="pending: F79 AI levels")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_f79_lower_cost_plans_the_cheap_recipe(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C2 and C3: "Lower cost" chooses by the AI's cost level."""
    fake_mealie.add_recipe("Lentil rice", ["lentils", "rice"])
    fake_mealie.add_recipe("Prawn linguine", ["prawns", "linguine"])
    fake_classifier.levels("Lentil rice", cost="low")
    fake_classifier.levels("Prawn linguine", cost="high")
    link_provider(logged_in_client)

    response = make_plan(logged_in_client, preferences=[LOWER_COST], seed=seed)

    assert planned(fake_mealie, response) == ["Lentil rice"]
    assert page(response).text("summary-lower-cost") == "1 of 1 meals low cost"


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_a_failed_classification_leaves_levels_not_known(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C3: if classification fails, the run carries on with the same notice, and recipes
    without levels are treated as not known."""
    _salad(fake_mealie, fake_classifier)
    fake_mealie.add_recipe("Heavy bake", ["cream", "potato"], calories=HIGH_CAL)
    link_provider(logged_in_client)
    fake_classifier.fail = True

    response = make_plan(logged_in_client, preferences=[LOWER_CALORIE, LOWER_COST])

    assert page(response).text("classify-notice") == NOTICE
    assert planned(fake_mealie, response) == ["Chicken salad"]
    assert slot_chips(response) == {}


@pytest.mark.skip(reason="pending: F79 AI levels")
def test_f79_without_a_provider_ai_levels_are_not_used(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD N1: with no provider linked, a recipe without nutrition figures has no level. Intake
    assumption: a stored "Lower cost" is kept by Regenerate."""
    _salad(fake_mealie, fake_classifier)
    link_provider(logged_in_client)
    made = make_plan(logged_in_client, preferences=ALL_PREFERENCES)
    logged_in_client.post("/settings/providers/anthropic/delete")

    regenerated = logged_in_client.post(f"/plans/{plan_id(made)}/regenerate")

    assert page(regenerated).text("plan-preferences") == (
        "Lower calorie · Higher protein · Lower cost"
    )
    assert all(found == {} for found in chips(regenerated).values())
