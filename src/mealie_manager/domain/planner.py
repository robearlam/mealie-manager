"""Fill plan slots with as few distinct ingredients as possible (F04). Pure."""

import random
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mealie_manager.domain.models import Recipe
from mealie_manager.domain.slots import Slot
from mealie_manager.domain.variety import is_allowed

MAX_NODES = 200_000
MAX_SECONDS = 5.0


@dataclass(frozen=True, slots=True)
class PlannedSlot:
    slot: Slot
    recipe: Recipe | None  # None = empty slot


@dataclass(frozen=True, slots=True)
class PlanOutcome:
    slots: tuple[PlannedSlot, ...]  # same order as the input slots
    empties: int
    distinct: int
    exhaustive: bool  # False when a budget stopped the search
    nodes: int


class _Search:
    """Depth-first branch and bound over slots; state is mutated and undone in place."""

    def __init__(
        self,
        keys: list[frozenset[int]],
        slot_dates: list[date],
        last_cook: list[date | None],
        no_repeat_days: int,
        rng: random.Random,
        monotonic: Callable[[], float],
        max_nodes: int,
        max_seconds: float,
    ) -> None:
        self.keys = keys
        self.slot_dates = slot_dates
        self.slot_count = len(slot_dates)
        self.last_cook = last_cook
        self.no_repeat_days = no_repeat_days
        self.rng = rng
        self.monotonic = monotonic
        self.max_nodes = max_nodes
        self.max_seconds = max_seconds
        self.started = monotonic()
        self.nodes = 0
        self.stopped = False
        self.counts: dict[int, int] = {}
        self.current = [-1] * self.slot_count
        self.best: tuple[int, int] | None = None
        self.best_assignment: list[int] = []

    def _over_budget(self) -> bool:
        if self.best is None:  # the first dive is always completed
            return False
        return self.nodes >= self.max_nodes or self.monotonic() - self.started >= self.max_seconds

    def _not_better(self, empties: int, distinct: int) -> bool:
        return self.best is not None and (empties, distinct) >= self.best

    def _new_keys(self, index: int) -> int:
        counts = self.counts
        return sum(1 for key in self.keys[index] if key not in counts)

    def _add(self, index: int) -> None:
        for key in self.keys[index]:
            self.counts[key] = self.counts.get(key, 0) + 1

    def _remove(self, index: int) -> None:
        for key in self.keys[index]:
            if self.counts[key] == 1:
                del self.counts[key]
            else:
                self.counts[key] -= 1

    def run(self, depth: int, empties: int) -> None:
        distinct = len(self.counts)
        if depth == self.slot_count:
            if self.best is None or (empties, distinct) < self.best:
                self.best = (empties, distinct)
                self.best_assignment = list(self.current)
            return
        day = self.slot_dates[depth]
        n = self.no_repeat_days
        free = [i for i in range(len(self.keys)) if is_allowed(self.last_cook[i], day, n)]
        if not free:
            self._step(depth, empties + 1, -1)
            return
        self.rng.shuffle(free)
        free.sort(key=self._new_keys)
        for index in free:
            if self._not_better(empties, distinct + self._new_keys(index)):
                break  # sorted by added keys, so the rest cannot be better either
            self._step(depth, empties, index)
            if self.stopped:
                return

    def _step(self, depth: int, empties: int, index: int) -> None:
        if self._over_budget():
            self.stopped = True
            return
        self.nodes += 1
        previous: date | None = None
        if index >= 0:
            previous = self.last_cook[index]
            self.last_cook[index] = self.slot_dates[depth]
            self._add(index)
        self.current[depth] = index
        if not self._not_better(empties, len(self.counts)):
            self.run(depth + 1, empties)
        if index >= 0:
            self._remove(index)
            self.last_cook[index] = previous


def plan_meals(
    recipes: Sequence[Recipe],
    slots: Sequence[Slot],
    staples: Collection[str],
    seed: int,
    *,
    no_repeat_days: int = 0,
    last_cooked: Mapping[str, date] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    max_nodes: int = MAX_NODES,
    max_seconds: float = MAX_SECONDS,
) -> PlanOutcome:
    """Fill ``slots`` minimising (empty slots, distinct ingredient keys) (F04, F12).

    A recipe may fill a slot only when the no-repeat window allows it, counting
    ``last_cooked`` (recipe id -> last date from Mealie) and earlier slots of this plan.
    """
    ordered = sorted(recipes, key=lambda recipe: recipe.id)
    key_ids: dict[str, int] = {}
    indexed = [
        frozenset(
            key_ids.setdefault(key, len(key_ids))
            for key in sorted(recipe.ingredient_keys)
            if key not in staples
        )
        for recipe in ordered
    ]
    rng = random.Random(seed)  # noqa: S311 - seeded tie-breaking, not security
    history = last_cooked or {}
    last_cook = [history.get(recipe.id) for recipe in ordered]
    slot_dates = [slot.date for slot in slots]
    search = _Search(
        indexed, slot_dates, last_cook, no_repeat_days, rng, monotonic, max_nodes, max_seconds
    )
    search.run(0, 0)
    planned = tuple(
        PlannedSlot(slot, ordered[index] if index >= 0 else None)
        for slot, index in zip(slots, search.best_assignment, strict=True)
    )
    empties, distinct = search.best if search.best is not None else (0, 0)
    return PlanOutcome(planned, empties, distinct, not search.stopped, search.nodes)
