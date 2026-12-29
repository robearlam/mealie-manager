"""The no-repeat window (F12). Pure: standard library only."""

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date, timedelta

from mealie_manager.domain.models import Meal, MealplanEntry, Recipe


def history_window(start: date, no_repeat_days: int) -> tuple[date, date] | None:
    """start-N+1 .. start-1, or None when N <= 1 (nothing to look at) (F12)."""
    if no_repeat_days <= 1:
        return None
    return start - timedelta(days=no_repeat_days - 1), start - timedelta(days=1)


def last_cooks(entries: Iterable[MealplanEntry], window: tuple[date, date]) -> dict[str, date]:
    """Latest date per recipe id, counting recipe-linked entries inside the window (F12)."""
    first, last = window
    latest: dict[str, date] = {}
    for entry in entries:
        if entry.recipe_id is None or not first <= entry.date <= last:
            continue
        known = latest.get(entry.recipe_id)
        if known is None or entry.date > known:
            latest[entry.recipe_id] = entry.date
    return latest


def is_allowed(last_cook: date | None, day: date, no_repeat_days: int) -> bool:
    """last_cook is None, or N > 0 and day - last_cook >= N days (F12)."""
    if last_cook is None:
        return True
    return no_repeat_days > 0 and day - last_cook >= timedelta(days=no_repeat_days)


def swap_allowed(cooks: Iterable[date], day: date, no_repeat_days: int) -> bool:
    """Every other cook is at least N days away from ``day``, before or after it (F10, F12)."""
    for cook in cooks:
        earlier, later = (cook, day) if cook <= day else (day, cook)
        if not is_allowed(earlier, later, no_repeat_days):
            return False
    return True


def blocked_days(
    cooks: Collection[date], days: Iterable[date], no_repeat_days: int
) -> frozenset[date]:
    """The ``days`` fewer than N days before or after a cook; none when N is 0 (F12, F82)."""
    if no_repeat_days <= 0:
        return frozenset()
    return frozenset(day for day in days if not swap_allowed(cooks, day, no_repeat_days))


def swap_options(
    recipes: Iterable[Recipe],
    day: date,
    no_repeat_days: int,
    history: Mapping[str, date],
    plan_cooks: Mapping[str, Sequence[date]],
    current_id: str | None,
    *,
    meal: Meal | None = None,
    meal_fit: Mapping[str, frozenset[Meal]] | None = None,
    rank: Mapping[str, tuple[int, int]] | None = None,
) -> tuple[Recipe, ...]:
    """Recipes the variety rule allows on ``day``, by name, without the current one (F10).

    With ``meal`` and ``meal_fit`` given, a recipe that does not suit ``meal`` is left out (C4).
    With ``rank`` (recipe id -> preference points, reuse), the most of each comes first (F76).
    """
    allowed: list[Recipe] = []
    for recipe in recipes:
        if recipe.id == current_id:
            continue
        if meal is not None and meal_fit is not None:
            fit = meal_fit.get(recipe.id)
            if fit is not None and meal not in fit:
                continue
        cooks = list(plan_cooks.get(recipe.id, ()))
        if recipe.id in history:
            cooks.append(history[recipe.id])
        if swap_allowed(cooks, day, no_repeat_days):
            allowed.append(recipe)
    ranks = rank or {}

    def order(recipe: Recipe) -> tuple[int, int, str, str]:
        points, reuse = ranks.get(recipe.id, (0, 0))
        return -points, -reuse, recipe.name, recipe.id

    return tuple(sorted(allowed, key=order))
