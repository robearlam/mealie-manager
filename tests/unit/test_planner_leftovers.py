import datetime as dt

import pytest

from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import (
    PlanOutcome,
    leftover_portions,
    plan_meals,
    serving_note,
)
from mealie_manager.domain.slots import build_slots

START = dt.date(2026, 11, 30)


def _recipe(name: str, servings: int | None, keys: list[str] | None = None) -> Recipe:
    return Recipe(name.lower(), name.lower(), name, servings, None, frozenset(keys or [name]))


def _kinds(outcome: PlanOutcome) -> list[SlotKind]:
    return [planned.kind for planned in outcome.slots]


def _leftovers(outcome: PlanOutcome) -> list[int]:
    return [i for i, p in enumerate(outcome.slots) if p.kind is SlotKind.LEFTOVER]


def _plan(
    recipes: list[Recipe],
    days: int,
    meals: list[Meal],
    mode: LeftoverMode,
    people: int = 2,
    seed: int = 1,
    no_repeat_days: int = 0,
) -> PlanOutcome:
    return plan_meals(
        recipes,
        build_slots(START, days, meals),
        set(),
        seed,
        no_repeat_days=no_repeat_days,
        people=people,
        leftovers=mode,
    )


def test_portions_and_note_helpers() -> None:
    assert leftover_portions(6, 2) == 4
    assert leftover_portions(None, 2) == 0
    assert leftover_portions(0, 2) == 0
    assert serving_note(2, 4) == "serves 2, cooking for 4"
    assert serving_note(4, 4) is None
    assert serving_note(None, 4) is None
    assert serving_note(0, 4) is None


@pytest.mark.parametrize("seed", range(5))
def test_same_meal_leftover_follows_the_cook_then_a_different_recipe(seed: int) -> None:
    big = _recipe("Big", 4)
    outcome = _plan(
        [big, _recipe("S1", 2), _recipe("S2", 2)],
        3,
        [Meal.DINNER],
        LeftoverMode.SAME_MEAL,
        seed=seed,
    )
    left = _leftovers(outcome)
    assert len(left) == 1
    i = left[0]
    assert outcome.slots[i - 1].recipe == big
    assert outcome.slots[i - 1].kind is SlotKind.RECIPE
    assert outcome.slots[i].recipe == big
    assert outcome.slots[i].leftover_of == outcome.slots[i - 1].slot
    assert outcome.empties == 0
    assert len(outcome.slots) == 3
    if i + 1 < 3:
        assert outcome.slots[i + 1].recipe != big


def test_next_day_lunch_feeds_tuesday_lunch() -> None:
    stew = _recipe("Stew", 4)
    outcome = _plan(
        [stew, _recipe("S1", 2), _recipe("S2", 2)],
        2,
        [Meal.LUNCH, Meal.DINNER],
        LeftoverMode.NEXT_DAY_LUNCH,
    )
    tuesday_lunch = outcome.slots[2]
    assert tuesday_lunch.slot.meal is Meal.LUNCH
    assert tuesday_lunch.kind is SlotKind.LEFTOVER
    assert tuesday_lunch.recipe == stew
    assert tuesday_lunch.leftover_of is not None
    assert tuesday_lunch.leftover_of.date == START


def test_surplus_portions_give_one_leftover_slot() -> None:
    outcome = _plan(
        [_recipe("Big", 6), _recipe("S1", 2), _recipe("S2", 2)],
        3,
        [Meal.DINNER],
        LeftoverMode.SAME_MEAL,
    )
    assert len(_leftovers(outcome)) == 1


@pytest.mark.parametrize(("servings", "expected"), [(3, 0), (4, 1), (None, 0), (0, 0), (2, 0)])
def test_servings_boundaries(servings: int | None, expected: int) -> None:
    outcome = _plan([_recipe("Only", servings)], 2, [Meal.DINNER], LeftoverMode.SAME_MEAL)
    assert len(_leftovers(outcome)) == expected


def test_none_mode_never_makes_leftovers() -> None:
    outcome = _plan([_recipe(n, 8) for n in ("A", "B", "C")], 3, [Meal.DINNER], LeftoverMode.NONE)
    assert _kinds(outcome) == [SlotKind.RECIPE] * 3
    assert len({p.recipe for p in outcome.slots}) == 3


def test_last_day_cook_has_no_leftover() -> None:
    outcome = _plan([_recipe("Big", 4)], 1, [Meal.DINNER], LeftoverMode.SAME_MEAL)
    assert _kinds(outcome) == [SlotKind.RECIPE]


def test_target_meal_not_in_plan_gives_no_leftover() -> None:
    outcome = _plan(
        [_recipe("Big", 4), _recipe("Big2", 4)], 2, [Meal.DINNER], LeftoverMode.NEXT_DAY_LUNCH
    )
    assert _leftovers(outcome) == []


def test_already_decided_target_keeps_the_earlier_source() -> None:
    first = _recipe("First", 4)
    second = _recipe("Second", 4)
    outcome = _plan(
        [first, second],
        2,
        [Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER],
        LeftoverMode.NEXT_DAY_LUNCH,
    )
    left = _leftovers(outcome)
    assert len(left) == 1
    origin = outcome.slots[left[0]].leftover_of
    assert origin is not None
    assert origin.date == START
    assert outcome.slots[left[0]].slot.meal is Meal.LUNCH


def test_leftover_slot_is_not_a_cook_and_makes_no_leftover() -> None:
    big = _recipe("Big", 4)
    outcome = _plan(
        [big, _recipe("S1", 4), _recipe("S2", 4)], 4, [Meal.DINNER], LeftoverMode.SAME_MEAL
    )
    kinds = _kinds(outcome)
    assert kinds.count(SlotKind.LEFTOVER) == 2
    for i, kind in enumerate(kinds):
        if kind is SlotKind.LEFTOVER:
            assert kinds[i - 1] is SlotKind.RECIPE
    # with no_repeat_days=0 each recipe is cooked once; a leftover is not a second cook
    cooked = [p.recipe for p in outcome.slots if p.kind is SlotKind.RECIPE]
    assert len(cooked) == len(set(cooked))


def test_empties_do_not_count_leftover_slots() -> None:
    outcome = _plan([_recipe("Big", 4)], 3, [Meal.DINNER], LeftoverMode.SAME_MEAL)
    assert _kinds(outcome) == [SlotKind.RECIPE, SlotKind.LEFTOVER, SlotKind.EMPTY]
    assert outcome.empties == 1


@pytest.mark.parametrize("seed", range(5))
def test_zero_empties_beats_fewer_ingredients_with_leftovers(seed: int) -> None:
    big = _recipe("Big", 4, ["p", "q", "r", "s"])
    library = [big, _recipe("Small1", 2, ["x"]), _recipe("Small2", 2, ["y"])]
    outcome = _plan(library, 3, [Meal.DINNER], LeftoverMode.SAME_MEAL, seed=seed)
    assert (outcome.empties, outcome.distinct) == (0, 5)
    assert _kinds(outcome) in (
        [SlotKind.RECIPE, SlotKind.LEFTOVER, SlotKind.RECIPE],
        [SlotKind.RECIPE, SlotKind.RECIPE, SlotKind.LEFTOVER],
    )
    assert big in {p.recipe for p in outcome.slots if p.kind is SlotKind.RECIPE}


def test_same_seed_same_outcome() -> None:
    library = [_recipe("Big", 4), _recipe("S1", 2), _recipe("S2", 2)]
    one = _plan(library, 3, [Meal.DINNER], LeftoverMode.SAME_MEAL, seed=7)
    two = _plan(list(reversed(library)), 3, [Meal.DINNER], LeftoverMode.SAME_MEAL, seed=7)
    assert one.slots == two.slots
