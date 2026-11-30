"""The no-repeat window (F12). Pure: standard library only."""

from collections.abc import Iterable
from datetime import date, timedelta

from mealie_manager.domain.models import MealplanEntry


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
