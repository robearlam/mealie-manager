"""Change PRD 003, C6: Regenerate gives a different plan."""

from typing import Any

import pytest

from tests.acceptance.helpers import kind, page, plan_id, post_plan, slots


def _planned(fake_mealie: Any, response: Any) -> set[str]:
    names_by_id = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    return {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    }


def _library(fake_mealie: Any, extra: list[str]) -> None:
    """Three recipes that share ingredients (so they make the first plan) and ``extra``
    unrelated ones."""
    for name in ("Dinner 1", "Dinner 2", "Dinner 3"):
        fake_mealie.add_recipe(name, ["chicken", "peppers", name.lower()])
    for name in extra:
        fake_mealie.add_recipe(name, [f"{name.lower()} main", f"{name.lower()} side"])


@pytest.mark.skip(reason="pending: F25 regenerate")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f25_six_recipes_regenerate_to_the_other_three(logged_in_client, fake_mealie, seed):
    """PRD C6: library of 6 dinner recipes, 3-dinner plan of A, B and D → Regenerate gives a
    plan made from the other 3 recipes."""
    _library(fake_mealie, ["Dinner 4", "Dinner 5", "Dinner 6"])
    created = post_plan(logged_in_client, days=3, seed=seed)
    first = _planned(fake_mealie, created)
    assert first == {"Dinner 1", "Dinner 2", "Dinner 3"}

    second = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate")

    assert _planned(fake_mealie, second) == {"Dinner 4", "Dinner 5", "Dinner 6"}


@pytest.mark.skip(reason="pending: F25 regenerate")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f25_four_recipes_regenerate_to_the_fourth_plus_two_old(
    logged_in_client, fake_mealie, seed
):
    """PRD C6: library of 4 dinner recipes, 3-dinner plan of A, B and D → Regenerate gives a
    plan with the 4th recipe plus 2 of A, B and D (the slot isn't left empty)."""
    _library(fake_mealie, ["Dinner 4"])
    created = post_plan(logged_in_client, days=3, seed=seed)
    first = _planned(fake_mealie, created)
    assert first == {"Dinner 1", "Dinner 2", "Dinner 3"}

    second = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate")

    chosen = _planned(fake_mealie, second)
    assert "Dinner 4" in chosen
    assert len(chosen) == 3
    assert len(chosen & first) == 2
    assert all(kind(e) == "recipe" for e in slots(page(second)).values())


@pytest.mark.skip(reason="pending: F25 regenerate")
def test_f25_three_recipes_may_repeat_in_any_order(logged_in_client, fake_mealie):
    """PRD C6: library of 3 recipes → Regenerate may return the same recipes, possibly in a
    different order."""
    _library(fake_mealie, [])
    created = post_plan(logged_in_client, days=3, seed=1)

    second = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate")

    assert _planned(fake_mealie, second) == {"Dinner 1", "Dinner 2", "Dinner 3"}
    assert all(kind(e) == "recipe" for e in slots(page(second)).values())


@pytest.mark.skip(reason="pending: F25 regenerate")
def test_f25_regenerate_keeps_the_variety_rule(logged_in_client, fake_mealie):
    """PRD C6: the variety rule and meal fit apply as usual. A recipe cooked yesterday in
    Mealie is not used, even by Regenerate, and a `Not a meal` recipe is not planned."""
    import datetime as dt

    _library(fake_mealie, ["Dinner 4", "Dinner 5"])
    fake_mealie.add_recipe("Garlic sauce", ["garlic"], tags=["Not a meal"])
    recent = fake_mealie.recipes[3]
    fake_mealie.add_mealplan(dt.date(2026, 11, 29), recipe=recent)
    created = post_plan(logged_in_client, days=3, seed=1)

    second = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate")

    chosen = _planned(fake_mealie, second)
    assert recent.name not in chosen
    assert "Garlic sauce" not in chosen
