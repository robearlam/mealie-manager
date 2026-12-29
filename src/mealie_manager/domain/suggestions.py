"""Where a web suggestion would go in a plan (F06). Pure: standard library and domain only."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import IngredientLabel, resolve
from mealie_manager.domain.models import MEAL_ORDER, Meal, Placement, SlotKind
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.variety import swap_allowed

_MEAL_RANK = {meal.value: rank for rank, meal in enumerate(MEAL_ORDER)}


@dataclass(frozen=True, slots=True)
class PlacementChoice:
    """The placement kind and the (date, meal) it targets; ``slot`` is None for ``none``."""

    kind: Placement
    slot: SlotKey | None


_NOWHERE = PlacementChoice(Placement.NONE, None)


def placement_fits(placement: Placement, slot_kind: SlotKind | None) -> bool:
    """Fill needs an empty slot; swap needs a cooked recipe; none or no slot never fits (F07)."""
    if slot_kind is None:
        return False
    if placement is Placement.FILL:
        return slot_kind is SlotKind.EMPTY
    if placement is Placement.SWAP:
        return slot_kind is SlotKind.RECIPE
    return False


def _ordered(slots: Sequence[SlotState]) -> list[SlotState]:
    return sorted(slots, key=lambda slot: (slot.date, _MEAL_RANK.get(slot.meal, 99)))


def union_keys(
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: frozenset[str],
) -> frozenset[str]:
    """Distinct non-staple keys over the given recipe slots."""
    keys: set[str] = set()
    for slot in slots:
        if slot.kind is SlotKind.RECIPE and slot.recipe_id is not None:
            keys.update(recipe_keys.get(slot.recipe_id, ()))
    return frozenset(keys) - staples


def shared_ingredients(
    keys: Iterable[str],
    labels: Mapping[str, IngredientLabel],
    staples: frozenset[str],
    plan_names: Collection[str],
) -> frozenset[str]:
    """The raw keys whose resolved name the plan already uses; staples never (C10).

    ``staples`` must already be normalised (``staple_set``).
    """
    return frozenset(
        key for key in keys if any(name in plan_names for name in resolve((key,), labels, staples))
    )


@dataclass(frozen=True, slots=True)
class SuggestionFit:
    """What placement needs to know about a suggestion (C5b, N2)."""

    names: Mapping[str, int]  # resolved name -> weight, staples already dropped
    meals: frozenset[Meal]  # meals it suits; empty means not a meal
    points: int = 0  # its preference points


def place(
    suggestion: SuggestionFit,
    slots: Sequence[SlotState],
    resolved: Mapping[str, Mapping[str, int]],
    cooks: Collection[date],
    no_repeat_days: int,
    *,
    locked: Collection[SlotKey] = (),
    points: Mapping[str, int] | None = None,
    counted: Sequence[Collection[str]] = (),
) -> PlacementChoice:
    """Fill the first allowed empty slot, else swap for more points, then reuse (F06, F76, C5b).

    Only slots whose meal the suggestion fits are targets. ``resolved`` maps recipe ids to their
    resolved names and weights, and ``points`` to their preference points (None: all 0).
    ``locked`` slots are never a target (an earlier suggestion took them) but still count toward
    the plan's points and reuse. A swap needs the plan's (points, reuse) to be strictly higher
    than now, so preference points come before reuse; ties go to the earlier slot. ``counted``
    holds the resolved names of each meal already in Mealie (F82): they join the reuse score, but
    are never targets and add no points.
    """
    fits = {meal.value for meal in suggestion.meals}
    ordered = _ordered(slots)
    taken = set(locked)
    allowed = [
        slot
        for slot in ordered
        if slot.key not in taken
        and slot.meal in fits
        and swap_allowed(cooks, slot.date, no_repeat_days)
    ]
    for slot in allowed:
        if slot.kind is SlotKind.EMPTY:
            return PlacementChoice(Placement.FILL, slot.key)
    cooked = [slot for slot in ordered if slot.kind is SlotKind.RECIPE]
    weights = name_weights([*resolved.values(), suggestion.names])

    def score(replaced: SlotKey | None) -> int:
        names = [
            suggestion.names if slot.key == replaced else resolved.get(slot.recipe_id or "", {})
            for slot in cooked
        ]
        return reuse_score([*names, *counted], weights)

    worth = points or {}
    total = sum(worth.get(slot.recipe_id or "", 0) for slot in cooked)
    current = (total, score(None))
    best: tuple[tuple[int, int], SlotKey] | None = None
    for slot in allowed:
        if slot.kind is not SlotKind.RECIPE:
            continue
        swapped = total - worth.get(slot.recipe_id or "", 0) + suggestion.points
        candidate = (swapped, score(slot.key))
        if best is None or candidate > best[0]:
            best = (candidate, slot.key)
    if best is not None and best[0] > current:
        return PlacementChoice(Placement.SWAP, best[1])
    return _NOWHERE
