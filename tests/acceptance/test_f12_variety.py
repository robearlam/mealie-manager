"""PRD feature 12: variety, the no-repeat window."""

from datetime import date, timedelta
from itertools import pairwise

import pytest

from tests.acceptance.helpers import (
    NO_RECIPE,
    kind,
    page,
    post_plan,
    recipe_id,
    set_planning,
    slot,
    slots,
)


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_recipe_planned_inside_the_window_is_not_used(logged_in_client, fake_mealie):
    """PRD F12: no_repeat_days=14, plan starting 2026-12-15, Mealie has "Chicken stir-fry"
    planned on 2026-12-05 → "Chicken stir-fry" is not in the plan."""
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    other = fake_mealie.add_recipe("Beef lasagne", ["beef mince", "pasta sheets"])
    fake_mealie.add_mealplan(date(2026, 12, 5), recipe=stir_fry)
    set_planning(logged_in_client, no_repeat_days=14)

    response = post_plan(logged_in_client, start="2026-12-15", days=1)

    element = slot(page(response), "2026-12-15")
    assert kind(element) == "recipe"
    assert recipe_id(element) == other.id


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_recipe_planned_just_outside_the_window_can_be_used(logged_in_client, fake_mealie):
    """PRD F12: no_repeat_days=14, the same stir-fry was last planned on 2026-11-30 (15 days
    before) → it can be planned."""
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_mealplan(date(2026, 11, 30), recipe=stir_fry)
    set_planning(logged_in_client, no_repeat_days=14)

    response = post_plan(logged_in_client, start="2026-12-15", days=1)

    element = slot(page(response), "2026-12-15")
    assert kind(element) == "recipe"
    assert recipe_id(element) == stir_fry.id


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_seven_day_window_in_a_fourteen_day_plan(logged_in_client, fake_mealie):
    """PRD F12: no_repeat_days=7, a 14-day dinner plan → no recipe is cooked twice within any
    7 days; a recipe cooked on day 1 can be cooked again on day 8 at the earliest."""
    for index in range(7):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])
    set_planning(logged_in_client, no_repeat_days=7)

    response = post_plan(logged_in_client, start="2026-12-01", days=14, seed=5)

    found = slots(page(response))
    assert all(kind(element) == "recipe" for element in found.values())
    cooked_on: dict[str, list[date]] = {}
    for (day, _), element in sorted(found.items()):
        cooked_on.setdefault(recipe_id(element), []).append(day)
    for days in cooked_on.values():
        for earlier, later in pairwise(days):
            assert later - earlier >= timedelta(days=7)


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_zero_window_still_never_cooks_twice_in_one_plan(logged_in_client, fake_mealie):
    """PRD F12: no_repeat_days=0, a 5-dinner plan → still 5 different recipes."""
    recent = fake_mealie.add_recipe("Recent dinner", ["lamb"])
    for index in range(5):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])
    fake_mealie.add_mealplan(date(2026, 11, 29), recipe=recent)
    set_planning(logged_in_client, no_repeat_days=0)

    response = post_plan(logged_in_client, start="2026-12-01", days=5)

    ids = [recipe_id(element) for element in slots(page(response)).values()]
    assert len(ids) == 5
    assert len(set(ids)) == 5


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_zero_window_ignores_mealie_history(logged_in_client, fake_mealie):
    """PRD F12: `0` turns off the history check."""
    only = fake_mealie.add_recipe("Only recipe", ["rice"])
    fake_mealie.add_mealplan(date(2026, 11, 30), recipe=only)
    set_planning(logged_in_client, no_repeat_days=0)

    response = post_plan(logged_in_client, start="2026-12-01", days=1)

    assert recipe_id(slot(page(response), "2026-12-01")) == only.id


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_recently_planned_library_leaves_every_slot_empty(logged_in_client, fake_mealie):
    """PRD F12: a library of 3 recipes, all planned in Mealie in the last 14 days, and
    no_repeat_days=14 with no LLM linked → every slot shows "No recipe — find more or leave
    empty". The app never repeats a recipe to fill a slot."""
    for index, day in enumerate((date(2026, 11, 20), date(2026, 11, 25), date(2026, 11, 29))):
        recipe = fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])
        fake_mealie.add_mealplan(day, recipe=recipe)
    set_planning(logged_in_client, no_repeat_days=14)

    response = post_plan(logged_in_client, start="2026-12-01", days=3)

    found = slots(page(response))
    assert len(found) == 3
    for element in found.values():
        assert kind(element) == "empty"
        assert NO_RECIPE in element.text


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_leftover_note_does_not_block_a_recipe(logged_in_client, fake_mealie):
    """PRD F12: Mealie has a note entry `Leftovers: Beef lasagne` on 2026-12-10 → "Beef
    lasagne" is not blocked by that note."""
    lasagne = fake_mealie.add_recipe("Beef lasagne", ["beef mince", "pasta sheets"])
    fake_mealie.add_mealplan(date(2026, 12, 10), title="Leftovers: Beef lasagne")
    set_planning(logged_in_client, no_repeat_days=14)

    response = post_plan(logged_in_client, start="2026-12-11", days=1)

    element = slot(page(response), "2026-12-11")
    assert kind(element) == "recipe"
    assert recipe_id(element) == lasagne.id


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_window_over_365_is_refused(logged_in_client):
    """PRD F12: setting no_repeat_days=400 → refused with `Must be between 0 and 365`."""
    response = set_planning(logged_in_client, no_repeat_days=400)

    assert response.status_code == 422
    assert page(response).text("error-no_repeat_days") == "Must be between 0 and 365"


@pytest.mark.skip(reason="pending: F12 variety")
def test_f12_window_accepts_the_boundaries(logged_in_client):
    """PRD F12: a whole number from 0 to 365."""
    assert set_planning(logged_in_client, no_repeat_days=0).status_code == 200
    assert set_planning(logged_in_client, no_repeat_days=365).status_code == 200
