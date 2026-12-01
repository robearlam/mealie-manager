"""Plan figures: ingredients to buy, shared ingredients, leftovers (F14, F15). Pure."""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import staple_set
from mealie_manager.domain.models import Placement, SlotKind
from mealie_manager.domain.suggestions import union_keys

_MINUS = chr(0x2212)


@dataclass(frozen=True, slots=True)
class PlanInsights:
    """Derived plan figures; ``shared_counts`` is sorted by key, only keys used 2+ times."""

    to_buy: int = 0
    shared_counts: tuple[tuple[str, int], ...] = ()
    leftovers: int = 0

    @property
    def shared(self) -> frozenset[str]:
        return frozenset(key for key, _ in self.shared_counts)

    def count_for(self, key: str) -> int:
        """How many cooked meals use ``key`` (0 when it is not shared)."""
        return dict(self.shared_counts).get(key, 0)


def plan_insights(
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: Collection[str],
) -> PlanInsights:
    """Count distinct, shared and leftover figures for a plan (F14, F15).

    ``recipe_keys`` holds each recipe's resolved ingredient names (C5).
    """
    ignore = staple_set(staples)
    counts: Counter[str] = Counter()
    leftovers = 0
    for slot in slots:
        if slot.kind is SlotKind.LEFTOVER:
            leftovers += 1
        elif slot.kind is SlotKind.RECIPE and slot.recipe_id is not None:
            counts.update(set(recipe_keys.get(slot.recipe_id, ())) - ignore)
    shared = tuple(sorted((key, n) for key, n in counts.items() if n >= 2))
    return PlanInsights(len(counts), shared, leftovers)


def suggestion_saving(
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: Collection[str],
    suggestion_keys: Collection[str],
    placement: Placement,
    target: SlotKey | None,
) -> int:
    """Change in ingredients to buy if the suggestion took its placement (F06).

    ``recipe_keys`` and ``suggestion_keys`` hold resolved ingredient names (C5).
    """
    if placement is Placement.NONE or target is None:
        return 0
    ignore = staple_set(staples)
    cooked = [slot for slot in slots if slot.kind is SlotKind.RECIPE]
    current = len(union_keys(cooked, recipe_keys, ignore))
    if placement is Placement.SWAP:
        cooked = [slot for slot in cooked if slot.key != target]
    new = union_keys(cooked, recipe_keys, ignore) | (frozenset(suggestion_keys) - ignore)
    return len(new) - current


def format_saving(delta: int) -> str:
    """Words for a change in the shopping list (F06)."""
    if delta == 0:
        return "no change to the shopping list"
    noun = "ingredient" if abs(delta) == 1 else "ingredients"
    sign = "+" if delta > 0 else _MINUS
    return f"{sign}{abs(delta)} {noun} to buy"
