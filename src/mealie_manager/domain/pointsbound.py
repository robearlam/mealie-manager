"""The most preference points the planner's remaining slots can still earn (ADR-029). Pure."""

from collections.abc import Sequence
from datetime import date

from mealie_manager.domain.models import Meal
from mealie_manager.domain.variety import is_allowed


def _cap(
    fits: frozenset[Meal],
    last_cook: date | None,
    slot_dates: Sequence[date],
    slot_meals: Sequence[Meal],
    no_repeat_days: int,
) -> int:
    """The most times a recipe can be cooked: every allowed date of a slot it fits, in order."""
    count = 0
    last = last_cook
    for day, meal in zip(slot_dates, slot_meals, strict=True):
        if meal in fits and is_allowed(last, day, no_repeat_days):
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


class PointsBound:
    """Cooks still available by points value, and slots still open per meal.

    The bound is the lower of a per-meal total and a whole-plan total, so it is never below what
    the remaining slots can earn. Every change the search makes must be undone.
    """

    def __init__(
        self,
        points: Sequence[int],
        fits: Sequence[frozenset[Meal]],
        last_cook: Sequence[date | None],
        slot_dates: Sequence[date],
        slot_meals: Sequence[Meal],
        no_repeat_days: int,
    ) -> None:
        self._points = points
        self._fits = fits
        self._meals = tuple(dict.fromkeys(slot_meals))
        size = max(points) + 1
        self._pool = [0] * size
        self._by_meal = {meal: [0] * size for meal in self._meals}
        for i, value in enumerate(points):
            cap = _cap(fits[i], last_cook[i], slot_dates, slot_meals, no_repeat_days)
            self._add(i, value, cap)
        self._slots_from = {meal: [0] * (len(slot_meals) + 1) for meal in self._meals}
        for meal, counts in self._slots_from.items():
            for depth in range(len(slot_meals) - 1, -1, -1):
                counts[depth] = counts[depth + 1] + (slot_meals[depth] == meal)
        self._claimed = dict.fromkeys(self._meals, 0)

    def _add(self, index: int, points: int, cooks: int) -> None:
        self._pool[points] += cooks
        for meal in self._meals:
            if meal in self._fits[index]:
                self._by_meal[meal][points] += cooks

    def use(self, index: int) -> None:
        self._add(index, self._points[index], -1)

    def release(self, index: int) -> None:
        self._add(index, self._points[index], 1)

    def claim(self, meal: Meal) -> None:
        """A leftover will take one slot of ``meal`` ahead."""
        self._claimed[meal] += 1

    def unclaim(self, meal: Meal) -> None:
        self._claimed[meal] -= 1

    def upper(self, depth: int) -> int:
        """Most points the cooked slots from ``depth`` on can still add."""
        per_meal = 0
        wanted = 0
        for meal in self._meals:
            slots = self._slots_from[meal][depth] - self._claimed[meal]
            per_meal += _top(self._by_meal[meal], slots)
            wanted += slots
        return min(per_meal, _top(self._pool, wanted))
