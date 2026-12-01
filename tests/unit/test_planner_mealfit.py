import datetime as dt

import pytest

from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.slots import build_slots
from mealie_manager.domain.variety import swap_options

START = dt.date(2026, 11, 30)
BREAKFAST = frozenset({Meal.BREAKFAST})
DINNER = frozenset({Meal.DINNER})


def _recipe(name: str, servings: int | None = None) -> Recipe:
    return Recipe(name.lower(), name.lower(), name, servings, None, frozenset({name.lower()}))


def _names(outcome: PlanOutcome) -> list[str | None]:
    return [p.recipe.name if p.recipe else None for p in outcome.slots]


@pytest.mark.parametrize("seed", range(6))
def test_slots_take_only_recipes_that_suit_their_meal(seed: int) -> None:
    recipes = [_recipe("Pancakes"), _recipe("Stew"), _recipe("Pie")]
    fit = {"pancakes": BREAKFAST, "stew": DINNER, "pie": DINNER}
    slots = build_slots(START, 1, [Meal.BREAKFAST, Meal.DINNER])
    outcome = plan_meals(recipes, slots, set(), seed, meal_fit=fit)
    assert _names(outcome)[0] == "Pancakes"
    assert _names(outcome)[1] in {"Stew", "Pie"}


@pytest.mark.parametrize("seed", range(10))
def test_a_not_a_meal_recipe_is_never_placed(seed: int) -> None:
    recipes = [_recipe("Mousse"), _recipe("Stew"), _recipe("Pie")]
    fit = {"mousse": frozenset[Meal]()}
    outcome = plan_meals(recipes, build_slots(START, 3, [Meal.DINNER]), set(), seed, meal_fit=fit)
    assert "Mousse" not in _names(outcome)


def test_no_mapping_or_missing_ids_mean_every_meal() -> None:
    recipes = [_recipe("A"), _recipe("B")]
    slots = build_slots(START, 2, [Meal.BREAKFAST])
    plain = plan_meals(recipes, slots, set(), 3)
    assert _names(plain) == _names(plan_meals(recipes, slots, set(), 3, meal_fit={}))
    assert plain.empties == 0
    assert plan_meals(recipes, slots, set(), 3, meal_fit={"other": frozenset()}).empties == 0


def test_fit_interacts_with_no_repeat() -> None:
    recipes = [_recipe("Stew"), _recipe("Pancakes")]
    fit = {"stew": DINNER, "pancakes": BREAKFAST}
    outcome = plan_meals(
        recipes, build_slots(START, 2, [Meal.DINNER]), set(), 1, no_repeat_days=7, meal_fit=fit
    )
    assert _names(outcome) in (["Stew", None], [None, "Stew"])
    assert outcome.empties == 1


def test_no_eligible_recipe_gives_empty_slots() -> None:
    outcome = plan_meals(
        [_recipe("Pancakes")],
        build_slots(START, 2, [Meal.DINNER]),
        set(),
        1,
        meal_fit={"pancakes": BREAKFAST},
    )
    assert [p.kind for p in outcome.slots] == [SlotKind.EMPTY, SlotKind.EMPTY]


@pytest.mark.parametrize(
    ("mode", "meals"),
    [
        (LeftoverMode.NEXT_DAY_LUNCH, [Meal.BREAKFAST, Meal.LUNCH]),
        (LeftoverMode.SAME_MEAL, [Meal.BREAKFAST]),
    ],
)
def test_leftover_slot_ignores_the_target_meal(mode: LeftoverMode, meals: list[Meal]) -> None:
    only = _recipe("Pancakes", servings=4)
    slots = build_slots(START, 2, meals)
    outcome = plan_meals(
        [only], slots, set(), 1, people=2, leftovers=mode, meal_fit={"pancakes": BREAKFAST}
    )
    kinds = [p.kind for p in outcome.slots]
    assert kinds[0] is SlotKind.RECIPE
    target = next(p for p in outcome.slots if p.kind is SlotKind.LEFTOVER)
    assert target.recipe == only
    assert target.leftover_of == slots[0]


def test_budget_cut_off_still_returns_a_plan() -> None:
    recipes = [_recipe(f"R{i}") for i in range(20)]
    outcome = plan_meals(
        recipes, build_slots(START, 7, [Meal.DINNER]), set(), 1, max_nodes=5, meal_fit={}
    )
    assert len(outcome.slots) == 7


def test_swap_options_apply_the_meal_filter() -> None:
    recipes = [_recipe("Pancakes"), _recipe("Stew"), _recipe("Mousse"), _recipe("Plain")]
    fit = {"pancakes": BREAKFAST, "stew": DINNER, "mousse": frozenset[Meal]()}
    options = swap_options(recipes, START, 0, {}, {}, None, meal=Meal.DINNER, meal_fit=fit)
    assert [r.name for r in options] == ["Plain", "Stew"]


def test_swap_options_without_meal_or_fit_are_unchanged() -> None:
    recipes = [_recipe("Mousse"), _recipe("Stew")]
    fit = {"mousse": frozenset[Meal]()}
    assert len(swap_options(recipes, START, 0, {}, {}, None)) == 2
    assert len(swap_options(recipes, START, 0, {}, {}, None, meal=Meal.DINNER)) == 2
    assert len(swap_options(recipes, START, 0, {}, {}, None, meal_fit=fit)) == 2
