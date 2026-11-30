from datetime import date

from mealie_manager.domain.edits import (
    SlotKey,
    SlotState,
    apply_clear,
    apply_swap,
    recompute_leftovers,
)
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.slots import leftover_target

D1, D2, D3 = date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)
BIG = Recipe("big", "big", "Big", 4, None, frozenset())
SMALL = Recipe("small", "small", "Small", 2, None, frozenset())
OTHER = Recipe("other", "other", "Other", 4, None, frozenset())
SERVINGS: dict[str, int | None] = {"big": 4, "small": 2, "other": 4}


def _cook(day: date, recipe: Recipe) -> SlotState:
    return SlotState(day, "dinner", SlotKind.RECIPE, recipe.id, recipe.name)


def _left(day: date, recipe: Recipe, source: SlotKey) -> SlotState:
    return SlotState(day, "dinner", SlotKind.LEFTOVER, recipe.id, recipe.name, source)


def _empty(day: date) -> SlotState:
    return SlotState(day, "dinner", SlotKind.EMPTY)


def _recompute(
    states: tuple[SlotState, ...],
    edited: SlotKey | None,
    mode: LeftoverMode = LeftoverMode.SAME_MEAL,
) -> tuple[SlotState, ...]:
    return recompute_leftovers(states, edited=edited, people=2, mode=mode, servings=SERVINGS)


def test_leftover_target_per_mode() -> None:
    assert leftover_target(D1, Meal.DINNER, LeftoverMode.NONE) is None
    assert leftover_target(D1, Meal.DINNER, LeftoverMode.SAME_MEAL) == (D2, Meal.DINNER)
    assert leftover_target(D1, Meal.DINNER, LeftoverMode.NEXT_DAY_LUNCH) == (D2, Meal.LUNCH)


def test_leftover_target_outside_the_plan_is_still_a_key() -> None:
    assert leftover_target(date(2026, 12, 31), Meal.LUNCH, LeftoverMode.SAME_MEAL) == (
        date(2027, 1, 1),
        Meal.LUNCH,
    )


def test_apply_swap_and_clear_change_only_that_slot() -> None:
    states = (_cook(D1, BIG), _cook(D2, SMALL))
    swapped = apply_swap(states, (D2, "dinner"), OTHER)
    assert swapped[0] == states[0]
    assert (swapped[1].kind, swapped[1].recipe_id, swapped[1].recipe_name) == (
        SlotKind.RECIPE,
        "other",
        "Other",
    )
    cleared = apply_clear(states, (D1, "dinner"))
    assert cleared[0] == _empty(D1)
    assert cleared[1] == states[1]


def test_clearing_the_source_empties_the_leftover() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")))
    result = _recompute(apply_clear(states, (D1, "dinner")), None)
    assert [s.kind for s in result] == [SlotKind.EMPTY, SlotKind.EMPTY]
    assert result[1] == _empty(D2)


def test_swapping_the_source_to_a_capable_recipe_reclaims_the_target() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")))
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, OTHER), edited)
    assert result[1] == _left(D2, OTHER, edited)


def test_swapping_the_source_to_a_small_recipe_leaves_the_target_empty() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")))
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, SMALL), edited)
    assert result[1] == _empty(D2)


def test_claim_needs_a_target_inside_the_plan() -> None:
    states = (_cook(D1, BIG),)
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, OTHER), edited)
    assert result == (_cook(D1, OTHER),)


def test_claim_skips_a_target_that_is_a_recipe() -> None:
    states = (_cook(D1, SMALL), _cook(D2, SMALL))
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, BIG), edited)
    assert result[1] == _cook(D2, SMALL)


def test_mode_none_never_claims() -> None:
    states = (_cook(D1, SMALL), _empty(D2))
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, BIG), edited, LeftoverMode.NONE)
    assert result[1] == _empty(D2)


def test_next_day_lunch_claims_the_lunch_slot() -> None:
    lunch = SlotState(D2, "lunch", SlotKind.EMPTY)
    states = (_cook(D1, SMALL), lunch)
    edited = (D1, "dinner")
    result = _recompute(apply_swap(states, edited, BIG), edited, LeftoverMode.NEXT_DAY_LUNCH)
    assert result[1] == SlotState(D2, "lunch", SlotKind.LEFTOVER, "big", "Big", edited)


def test_a_user_cleared_leftover_is_not_refilled_by_an_edit_elsewhere() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")), _cook(D3, SMALL))
    cleared = apply_clear(states, (D2, "dinner"))
    edited = (D3, "dinner")
    result = _recompute(apply_swap(cleared, edited, OTHER), edited)
    assert result[1] == _empty(D2)
    assert result[0] == _cook(D1, BIG)


def test_a_leftover_slot_never_claims() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")), _empty(D3))
    result = _recompute(states, (D2, "dinner"))
    assert result[2] == _empty(D3)


def test_clearing_a_leftover_never_refills_it() -> None:
    states = (_cook(D1, BIG), _left(D2, BIG, (D1, "dinner")))
    result = _recompute(apply_clear(states, (D2, "dinner")), None)
    assert result[1] == _empty(D2)
