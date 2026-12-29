"""The most preference points the planner's remaining slots can still earn (ADR-029). Pure."""

from collections.abc import Collection, Sequence
from datetime import date
from itertools import combinations

from mealie_manager.domain.models import Meal
from mealie_manager.domain.variety import is_allowed


def _cap(
    fits: frozenset[Meal],
    last_cook: date | None,
    slot_dates: Sequence[date],
    slot_meals: Sequence[Meal],
    no_repeat_days: int,
    blocked: Collection[date],
) -> int:
    """The most times a recipe can be cooked: every allowed date of a slot it fits, in order."""
    count = 0
    last = last_cook
    for day, meal in zip(slot_dates, slot_meals, strict=True):
        if meal in fits and day not in blocked and is_allowed(last, day, no_repeat_days):
            count += 1
            last = day
    return count


def _top(available: Sequence[int], wanted: int) -> int:
    """The points of the ``wanted`` best cooks; ``available[p]`` cooks are worth ``p`` points."""
    total = 0
    for points in range(len(available) - 1, 0, -1):
        if wanted <= 0:
            break
        taken = min(wanted, available[points])
        total += points * taken
        wanted -= taken
    return total


def _best_slots(plain: Sequence[int], claiming: Sequence[int], slots: int, free: int) -> int:
    """The points of the best use of ``slots``, where a claiming cook also fills a leftover slot.

    The ``free`` best claiming cooks, and every plain cook, fill one slot; every other claiming
    cook fills two. Slots are filled fractionally, counted in half points and rounded down.
    """
    units = [0] * (2 * len(plain) - 1)
    for points in range(len(plain) - 1, -1, -1):
        alone = min(free, claiming[points])
        free -= alone
        units[2 * points] += plain[points] + alone
        units[points] += 2 * (claiming[points] - alone)
    return _top(units, slots) // 2


class PointsBound:
    """Cooks still available by points value, and which slots ahead are claimed by leftovers.

    Cooks that can make leftovers (``claimers``) are kept apart: unless there is no open target
    (``targets``, a slot index or -1 per slot) they use two slots. The bound is the lower of a
    per-meal total and a whole-plan total, so it is never below what the remaining slots can
    earn. Every change the search makes must be undone.
    """

    def __init__(
        self,
        points: Sequence[int],
        fits: Sequence[frozenset[Meal]],
        last_cook: Sequence[date | None],
        slot_dates: Sequence[date],
        slot_meals: Sequence[Meal],
        no_repeat_days: int,
        *,
        targets: Sequence[int] | None = None,
        claimers: Sequence[bool] | None = None,
        blocked: Sequence[frozenset[date]] | None = None,
    ) -> None:
        self._points = points
        self._blocked = blocked if blocked is not None else (frozenset[date](),) * len(points)
        self._fits = fits
        self._last_cook = last_cook  # read live: the search updates it as it cooks
        self._slot_dates = tuple(slot_dates)
        self._no_repeat_days = no_repeat_days
        self._slot_meals = tuple(slot_meals)
        self._meals = tuple(dict.fromkeys(slot_meals))
        self._targets = tuple(targets) if targets is not None else (-1,) * len(slot_meals)
        self._claimers = claimers if claimers is not None else (False,) * len(points)
        size = max(points) + 1
        # Indexed by whether the cook claims: (plain, claiming).
        self._pool = ([0] * size, [0] * size)
        self._by_meal = {meal: ([0] * size, [0] * size) for meal in self._meals}
        for i, value in enumerate(points):
            cap = _cap(
                fits[i], last_cook[i], slot_dates, slot_meals, no_repeat_days, self._blocked[i]
            )
            self._add(i, value, cap)
        self._claimed = [False] * len(slot_meals)

    def _add(self, index: int, points: int, cooks: int) -> None:
        claims = self._claimers[index]
        self._pool[claims][points] += cooks
        for meal in self._meals:
            if meal in self._fits[index]:
                self._by_meal[meal][claims][points] += cooks

    def use(self, index: int) -> None:
        self._add(index, self._points[index], -1)

    def release(self, index: int) -> None:
        self._add(index, self._points[index], 1)

    def claim(self, slot: int) -> None:
        """A leftover will take the slot at index ``slot``."""
        self._claimed[slot] = True

    def unclaim(self, slot: int) -> None:
        self._claimed[slot] = False

    def target_outlook(self, depth: int, target: int) -> tuple[bool, int]:
        """What the open slot ``target`` would get without the leftovers of the cook at ``depth``.

        Whether the cook at ``depth`` should make them because the slot may otherwise be wasted,
        and the most points one cook allowed on its date could earn there. It should when that
        leaves fewer slots empty after ``depth``, unless a later slot can make the same leftovers
        at a lower cost in points.
        """
        earnable = max(self._best_points(target)[0], 0)
        ahead = [i for i in range(depth + 1, len(self._slot_meals)) if not self._claimed[i]]
        if not self._fewer_empties(ahead, self._slot_meals[target]):
            return False, earnable
        cost = self._claim_cost(depth)
        later = (self._claim_cost(i) for i in ahead if self._targets[i] == target)
        cheaper = cost is not None and any(c is not None and c < cost for c in later)
        return not cheaper, earnable

    def _fewer_empties(self, slots: Sequence[int], meal: Meal) -> bool:
        """Whether one ``meal`` slot fewer among ``slots`` leaves fewer of them empty overall.

        The slots left empty are the largest shortage of cooks over any set of meals, so it falls
        only if every set with that shortage includes ``meal``.
        """
        worst, in_every = 0, False
        for size in range(1, len(self._meals) + 1):
            for meals in combinations(self._meals, size):
                short = self._shortage([i for i in slots if self._slot_meals[i] in meals])
                if short > worst:
                    worst, in_every = short, meal in meals
                elif short == worst:
                    in_every = in_every and meal in meals
        return in_every

    def _shortage(self, slots: Sequence[int]) -> int:
        """How many of ``slots`` have no cook the no-repeat window allows."""
        dates = [self._slot_dates[i] for i in slots]
        meals = [self._slot_meals[i] for i in slots]
        cooks = 0
        for fits, last, blocked in zip(self._fits, self._last_cook, self._blocked, strict=True):
            if cooks >= len(slots):
                break
            cooks += _cap(fits, last, dates, meals, self._no_repeat_days, blocked)
        return max(len(slots) - cooks, 0)

    def _claim_cost(self, slot: int) -> int | None:
        """Points given up by making leftovers in ``slot``; None when no recipe can."""
        best, claiming = self._best_points(slot)
        return None if claiming < 0 else best - claiming

    def _best_points(self, slot: int) -> tuple[int, int]:
        """The most points of a recipe allowed in ``slot``, of any and of a claiming one; or -1."""
        day, meal = self._slot_dates[slot], self._slot_meals[slot]
        best = claiming = -1
        for i, points in enumerate(self._points):
            if (
                meal in self._fits[i]
                and day not in self._blocked[i]
                and is_allowed(self._last_cook[i], day, self._no_repeat_days)
            ):
                best = max(best, points)
                if self._claimers[i]:
                    claiming = max(claiming, points)
        return best, claiming

    def upper(self, depth: int) -> int:
        """Most points the cooked slots from ``depth`` on can still add."""
        slots = dict.fromkeys(self._meals, 0)
        targets: set[int] = set()
        same_meal: dict[Meal, set[int]] = {meal: set() for meal in self._meals}
        for index in range(depth, len(self._slot_meals)):
            if self._claimed[index]:
                continue
            meal = self._slot_meals[index]
            slots[meal] += 1
            target = self._targets[index]
            if target >= 0 and not self._claimed[target]:
                targets.add(target)
                if self._slot_meals[target] == meal:
                    same_meal[meal].add(target)
        per_meal = sum(
            _best_slots(*self._by_meal[meal], slots[meal], slots[meal] - len(same_meal[meal]))
            for meal in self._meals
        )
        wanted = sum(slots.values())
        return min(per_meal, _best_slots(*self._pool, wanted, wanted - len(targets)))
