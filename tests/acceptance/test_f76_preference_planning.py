"""Change PRD 014, C2: the planner follows preferences before ingredient reuse.

Levels come from Mealie's nutrition figures, so no AI provider is needed.
"""

import re

import pytest

from tests.acceptance.helpers import kind, page, slots
from tests.acceptance.preference_helpers import (
    HIGH_CAL,
    HIGHER_PROTEIN,
    LOW_CAL,
    LOW_PROTEIN,
    LOWER_CALORIE,
    MEDIUM_CAL,
    MEDIUM_PROTEIN,
    make_plan,
    planned,
    preference_library,
    swap_url,
)

SEEDS = [1, 2, 3, 4]
OPTION = re.compile(r"^option-")


@pytest.mark.skip(reason="pending: F76 preference planning")
@pytest.mark.parametrize("seed", SEEDS)
def test_f76_lower_calorie_beats_more_reuse(logged_in_client, fake_mealie, seed):
    """PRD C2: 2 lunches, "Lower calorie" → A + D (2 + 2 points), although A + B shares more."""
    preference_library(fake_mealie)

    response = make_plan(
        logged_in_client, days=2, meals=["lunch"], preferences=[LOWER_CALORIE], seed=seed
    )

    assert planned(fake_mealie, response) == ["Chicken salad", "Lentil soup"]


@pytest.mark.skip(reason="pending: F76 preference planning")
@pytest.mark.parametrize("seed", SEEDS)
def test_f76_reuse_decides_between_equal_points(logged_in_client, fake_mealie, seed):
    """PRD C2: 2 lunches, "Lower calorie" and "Higher protein" → A + B and A + D tie on 7
    points, and reuse decides: A + B."""
    preference_library(fake_mealie)

    response = make_plan(
        logged_in_client,
        days=2,
        meals=["lunch"],
        preferences=[LOWER_CALORIE, HIGHER_PROTEIN],
        seed=seed,
    )

    assert planned(fake_mealie, response) == ["Chicken salad", "Chicken wrap"]


@pytest.mark.skip(reason="pending: F76 preference planning")
def test_f76_preferences_never_leave_a_slot_empty(logged_in_client, fake_mealie):
    """PRD C2: 4 lunches, "Lower calorie" → all four recipes are planned, C included."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, days=4, meals=["lunch"], preferences=[LOWER_CALORIE])

    assert all(kind(element) == "recipe" for element in slots(page(response)).values())
    assert planned(fake_mealie, response) == [
        "Cheese toastie",
        "Chicken salad",
        "Chicken wrap",
        "Lentil soup",
    ]


@pytest.mark.skip(reason="pending: F76 preference planning")
@pytest.mark.parametrize("seed", SEEDS)
def test_f76_an_unknown_level_beats_the_unwanted_one(logged_in_client, fake_mealie, seed):
    """PRD C2: a recipe with no known calorie level earns 1 point, more than a high one."""
    fake_mealie.add_recipe("Unmeasured pie", ["leek", "pastry"])
    fake_mealie.add_recipe("Heavy bake", ["cream", "potato"], calories=HIGH_CAL)

    response = make_plan(logged_in_client, preferences=[LOWER_CALORIE], seed=seed)

    assert planned(fake_mealie, response) == ["Unmeasured pie"]


@pytest.mark.skip(reason="pending: F76 preference planning")
@pytest.mark.parametrize("sharer", ["Unmeasured pie", "Medium pie"])
def test_f76_unknown_scores_the_same_as_medium(logged_in_client, fake_mealie, sharer):
    """PRD C2: no known calorie level earns 1 point, the same as a medium recipe, so reuse
    decides between them whichever of the two shares ingredients."""
    fake_mealie.add_recipe("Light salad", ["leek", "lettuce"], calories=LOW_CAL)
    other = {"Unmeasured pie": "Medium pie", "Medium pie": "Unmeasured pie"}[sharer]
    figures = {"Unmeasured pie": None, "Medium pie": MEDIUM_CAL}
    fake_mealie.add_recipe(sharer, ["leek", "pastry"], calories=figures[sharer])
    fake_mealie.add_recipe(other, ["cream", "potato"], calories=figures[other])

    for seed in SEEDS:
        response = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE], seed=seed)

        assert planned(fake_mealie, response) == sorted(["Light salad", sharer])


@pytest.mark.skip(reason="pending: F76 preference planning")
@pytest.mark.parametrize("seed", SEEDS)
def test_f76_higher_protein_picks_the_high_protein_recipe(logged_in_client, fake_mealie, seed):
    """PRD C2: 2 points at high protein, 1 at medium, 0 at low."""
    fake_mealie.add_recipe("Plain rice", ["rice", "butter"], protein=LOW_PROTEIN)
    fake_mealie.add_recipe("Bean bowl", ["beans", "corn"], protein=MEDIUM_PROTEIN)
    fake_mealie.add_recipe("Steak plate", ["steak", "chips"], protein="40 g")

    response = make_plan(logged_in_client, preferences=[HIGHER_PROTEIN], seed=seed)

    assert planned(fake_mealie, response) == ["Steak plate"]


@pytest.mark.skip(reason="pending: F76 preference planning")
def test_f76_swap_options_list_the_most_points_first(logged_in_client, fake_mealie):
    """PRD C2: the swap options list the recipes with the most preference points first. By name
    alone "Cheese toastie" would come before "Chicken wrap"."""
    library = preference_library(fake_mealie)
    made = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE])
    soup = next(
        day for (day, _), element in slots(page(made)).items() if "Lentil soup" in element.text
    )

    options = page(logged_in_client.get(swap_url(made, soup.isoformat())))

    offered = [element.testid.removeprefix("option-") for element in options.matching(OPTION)]
    assert offered == [library["Chicken wrap"].id, library["Cheese toastie"].id]
