"""Editing a generated plan: swap, clear and leftover recompute (F10). Pure."""

import dataclasses
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mealie_manager.domain.models import MEAL_ORDER, LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import leftover_portions
from mealie_manager.domain.slots import leftover_target

type SlotKey = tuple[date, str]

_MEAL_RANK = {meal.value: rank for rank, meal in enumerate(MEAL_ORDER)}


@dataclass(frozen=True, slots=True)
class SlotState:
    """One plan slot as the edit rules see it; ``source`` is the cooked slot of a leftover."""

    date: date
    meal: str
    kind: SlotKind
    recipe_id: str | None = None
    recipe_name: str | None = None
    source: SlotKey | None = None

    @property
    def key(self) -> SlotKey:
        return (self.date, self.meal)


def _emptied(state: SlotState) -> SlotState:
    return dataclasses.replace(
        state, kind=SlotKind.EMPTY, recipe_id=None, recipe_name=None, source=None
    )


def apply_swap(states: Sequence[SlotState], key: SlotKey, recipe: Recipe) -> tuple[SlotState, ...]:
    """Set the slot at ``key`` to cook ``recipe`` (F10)."""
    return tuple(
        dataclasses.replace(
            state, kind=SlotKind.RECIPE, recipe_id=recipe.id, recipe_name=recipe.name, source=None
        )
        if state.key == key
        else state
        for state in states
    )


def apply_clear(states: Sequence[SlotState], key: SlotKey) -> tuple[SlotState, ...]:
    """Empty the slot at ``key`` (F10)."""
    return tuple(_emptied(state) if state.key == key else state for state in states)


def recompute_leftovers(
    states: Sequence[SlotState],
    *,
    edited: SlotKey | None,
    people: int,
    mode: LeftoverMode,
    servings: Mapping[str, int | None],
) -> tuple[SlotState, ...]:
    """One forward pass: a leftover whose source is gone becomes empty (F10).

    Only the ``edited`` slot may claim its target for leftovers, and only when the target is
    empty, so clearing a leftover slot is never undone by an unrelated edit.
    """
    ordered = sorted(states, key=lambda state: (state.date, _MEAL_RANK.get(state.meal, 99)))
    final: dict[SlotKey, SlotState] = {}
    for state in ordered:
        if state.kind is SlotKind.LEFTOVER:
            origin = final.get(state.source) if state.source is not None else None
            if (
                origin is None
                or origin.kind is not SlotKind.RECIPE
                or origin.recipe_id != state.recipe_id
            ):
                state = _emptied(state)
        final[state.key] = state
    _claim(final, edited, people, mode, servings)
    return tuple(final[state.key] for state in ordered)


def _claim(
    final: dict[SlotKey, SlotState],
    edited: SlotKey | None,
    people: int,
    mode: LeftoverMode,
    servings: Mapping[str, int | None],
) -> None:
    cooked = final.get(edited) if edited is not None else None
    if cooked is None or cooked.kind is not SlotKind.RECIPE or cooked.recipe_id is None:
        return
    if leftover_portions(servings.get(cooked.recipe_id), people) < people:
        return
    target = leftover_target(cooked.date, Meal(cooked.meal), mode)
    if target is None:
        return
    key = (target[0], target[1].value)
    slot = final.get(key)
    if slot is not None and slot.kind is SlotKind.EMPTY:
        final[key] = dataclasses.replace(
            slot,
            kind=SlotKind.LEFTOVER,
            recipe_id=cooked.recipe_id,
            recipe_name=cooked.recipe_name,
            source=cooked.key,
        )
