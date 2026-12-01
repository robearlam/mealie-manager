"""Where a web suggestion would go in a plan (F06). Pure: standard library and domain only."""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import staple_set
from mealie_manager.domain.models import MEAL_ORDER, Placement, SlotKind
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


def place(
    suggestion_keys: Collection[str],
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: Collection[str],
    cooks: Collection[date],
    no_repeat_days: int,
    *,
    locked: Collection[SlotKey] = (),
) -> PlacementChoice:
    """Fill the first allowed empty slot, else swap the best allowed cooked slot (F06).

    ``locked`` slots are never a target (an earlier suggestion took them) but still count
    toward the distinct-ingredient union.
    """
    ignore = staple_set(staples)
    ordered = _ordered(slots)
    taken = set(locked)
    allowed = [
        slot
        for slot in ordered
        if slot.key not in taken and swap_allowed(cooks, slot.date, no_repeat_days)
    ]
    for slot in allowed:
        if slot.kind is SlotKind.EMPTY:
            return PlacementChoice(Placement.FILL, slot.key)
    cooked = [slot for slot in ordered if slot.kind is SlotKind.RECIPE]
    current = len(union_keys(cooked, recipe_keys, ignore))
    extra = frozenset(suggestion_keys) - ignore
    best: tuple[int, SlotKey] | None = None
    for slot in allowed:
        if slot.kind is not SlotKind.RECIPE:
            continue
        others = [other for other in cooked if other.key != slot.key]
        count = len(union_keys(others, recipe_keys, ignore) | extra)
        if best is None or count < best[0]:
            best = (count, slot.key)
    if best is not None and best[0] < current:
        return PlacementChoice(Placement.SWAP, best[1])
    return _NOWHERE
