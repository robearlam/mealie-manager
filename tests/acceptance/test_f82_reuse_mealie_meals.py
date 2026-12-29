"""Change PRD 014, N4: reuse ingredients from meals already in Mealie.

The plan form field is ``reuse_existing`` (``on``); a post without it is unticked.
"""

import re
from datetime import date
from typing import Any

import pytest

from tests.acceptance.helpers import (
    link_provider,
    page,
    plan_id,
    set_planning,
    slots,
)
from tests.acceptance.preference_helpers import make_plan, planned

START = "2026-12-28"
THE_28TH = date(2026, 12, 28)
TIMES = chr(0x00D7)
LINE = "Counting 1 meal already in Mealie: Chicken stir-fry"


def _stir_fry(fake_mealie: Any) -> Any:
    return fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])


def _library(fake_mealie: Any) -> Any:
    """Only the counted stir-fry decides between the two lunch candidates."""
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce", "tomato"])
    fake_mealie.add_recipe("Lentil soup", ["lentils", "carrot", "onion"])
    stir_fry = _stir_fry(fake_mealie)
    fake_mealie.add_mealplan(THE_28TH, recipe=stir_fry)
    return stir_fry


def _lunches(client: Any, days: int = 1, reuse: bool = True, seed: int = 1) -> Any:
    return make_plan(
        client, start=START, days=days, meals=["lunch"], reuse_existing=reuse, seed=seed
    )


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_the_checkbox_is_ticked_by_default(logged_in_client):
    """PRD N4: the form has the checkbox, ticked by default; unticking it sticks."""
    fresh = page(logged_in_client.get("/"))
    edited = page(logged_in_client.get(f"/?start={START}&meals=lunch"))

    assert "checked" in fresh.named("input", "reuse_existing")[0].attrs
    assert "checked" not in edited.named("input", "reuse_existing")[0].attrs


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_f82_counted_ingredients_drive_the_choice(logged_in_client, fake_mealie, seed):
    """PRD N4: the plan prefers the recipe that shares chicken with the stir-fry; the `chicken`
    chip counts the stir-fry; and the line names it."""
    _library(fake_mealie)

    response = _lunches(logged_in_client, seed=seed)

    assert planned(fake_mealie, response) == ["Chicken salad"]
    assert page(response).text("shared-chicken") == f"chicken {TIMES}2"
    assert page(response).text("counted-meals") == LINE
    assert page(response).text("summary-to-buy") == "3"


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_unticked_plans_as_before(logged_in_client, fake_mealie):
    """PRD N4: the same, with the checkbox unticked → the plan is made as today, and there is no
    line."""
    _library(fake_mealie)

    response = _lunches(logged_in_client, reuse=False)

    assert not page(response).has("counted-meals")
    assert not page(response).has("shared-chicken")


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_save_leaves_the_counted_entry_alone(logged_in_client, fake_mealie):
    """PRD N4: save that plan → Mealie gains the lunch entries and a shopping list with the lunch
    recipes' ingredients only. The stir-fry entry is untouched."""
    stir_fry = _library(fake_mealie)
    original = fake_mealie.mealplans[0]
    made = _lunches(logged_in_client)

    logged_in_client.post(f"/plans/{plan_id(made)}/save")

    assert original in fake_mealie.mealplans
    assert (original.date, original.entry_type, original.recipe_id) == (
        THE_28TH,
        "dinner",
        stir_fry.id,
    )
    added = [entry for entry in fake_mealie.mealplans if entry is not original]
    assert [entry.entry_type for entry in added] == ["lunch"]
    (shopping,) = fake_mealie.shopping_lists
    assert shopping.recipe_ids == [added[0].recipe_id]
    assert stir_fry.id not in shopping.recipe_ids


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_notes_and_slots_being_planned_are_not_counted(logged_in_client, fake_mealie):
    """PRD N4: a note `Leftovers: Beef lasagne` is not counted, nor is an entry already in a slot
    this plan is filling."""
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    stir_fry = _stir_fry(fake_mealie)
    fake_mealie.add_mealplan(THE_28TH, title="Leftovers: Beef lasagne")
    fake_mealie.add_mealplan(date(2026, 12, 28), recipe=stir_fry, entry_type="lunch")

    response = _lunches(logged_in_client)

    assert not page(response).has("counted-meals")


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_a_counted_meal_is_a_cook_for_no_repeat(logged_in_client, fake_mealie):
    """PRD N4: `no_repeat_days=7` and "Chicken salad" is already in Mealie as dinner on
    `2026-12-29` → it is not planned for lunch on any of the five days."""
    salad = fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    for index in range(5):
        fake_mealie.add_recipe(f"Other {index}", [f"thing {index}"])
    fake_mealie.add_mealplan(date(2026, 12, 29), recipe=salad)
    set_planning(logged_in_client, no_repeat_days=7)

    response = _lunches(logged_in_client, days=5)

    assert "Chicken salad" not in planned(fake_mealie, response)
    assert len(planned(fake_mealie, response)) == 5


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_no_repeat_off_blocks_nothing(logged_in_client, fake_mealie):
    """Intake reading: with `no_repeat_days=0`, counted meals do not block a recipe."""
    salad = fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    fake_mealie.add_mealplan(THE_28TH, recipe=salad)
    set_planning(logged_in_client, no_repeat_days=0)

    response = _lunches(logged_in_client)

    assert planned(fake_mealie, response) == ["Chicken salad"]


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_the_counted_meals_stay_until_regenerate(logged_in_client, fake_mealie):
    """PRD N4: the plan remembers which meals it counted; Regenerate reads Mealie again."""
    stir_fry = _library(fake_mealie)
    made = _lunches(logged_in_client)
    fake_mealie.add_mealplan(date(2026, 12, 28), recipe=stir_fry)

    shown = logged_in_client.get(f"/plans/{plan_id(made)}")
    regenerated = logged_in_client.post(f"/plans/{plan_id(made)}/regenerate")

    assert page(shown).text("counted-meals") == LINE
    assert (
        page(regenerated).text("counted-meals").startswith("Counting 2 meals already in Mealie: ")
    )


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_the_web_search_is_asked_to_use_counted_ingredients(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD N4: counted ingredients count in what the web search is asked to use."""
    _library(fake_mealie)
    link_provider(logged_in_client)

    _lunches(logged_in_client)

    assert "soy sauce" in fake_finder.calls[0].ingredients


@pytest.mark.skip(reason="pending: F82 reuse meals in Mealie")
def test_f82_an_unreadable_meal_plan_fails_the_run(logged_in_client, fake_mealie):
    """PRD N4: if Mealie can't be read for this, the run fails the way it does when the history
    can't be read."""
    _library(fake_mealie)
    set_planning(logged_in_client, no_repeat_days=0)
    fake_mealie.fail_request("GET", "/api/households/mealplans")

    response = _lunches(logged_in_client)

    assert page(response).text("plan-status")
    assert slots(page(response)) == {}
    assert not page(logged_in_client.get("/plans")).matching(re.compile(r"^plan-list-item-"))
