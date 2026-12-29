from datetime import date, timedelta

import pytest

from mealie_manager.domain.models import MealplanEntry
from mealie_manager.domain.variety import blocked_days, history_window, is_allowed, last_cooks

START = date(2026, 12, 15)


def _entry(day: date, recipe_id: str | None, title: str | None = None) -> MealplanEntry:
    return MealplanEntry(day, "dinner", recipe_id, title)


@pytest.mark.parametrize(
    ("no_repeat_days", "offsets"),
    [(0, []), (1, [0]), (3, [-2, -1, 0, 1, 2])],
)
def test_blocked_days_lie_fewer_than_n_days_either_side_of_a_cook(
    no_repeat_days: int, offsets: list[int]
) -> None:
    days = [START + timedelta(days=offset) for offset in range(-4, 5)]

    found = blocked_days([START], days, no_repeat_days)

    assert sorted((day - START).days for day in found) == offsets


@pytest.mark.parametrize("days", [0, 1])
def test_window_is_empty_for_zero_and_one(days: int) -> None:
    assert history_window(START, days) is None


def test_window_for_two_is_the_day_before() -> None:
    assert history_window(START, 2) == (date(2026, 12, 14), date(2026, 12, 14))


def test_window_for_fourteen_covers_thirteen_days() -> None:
    first, last = history_window(START, 14) or (START, START)
    assert (first, last) == (date(2026, 12, 2), date(2026, 12, 14))
    assert (last - first).days + 1 == 13


def test_window_for_365_covers_364_days() -> None:
    first, last = history_window(START, 365) or (START, START)
    assert (last - first).days + 1 == 364


def test_last_cooks_keeps_the_latest_date_per_recipe() -> None:
    window = (date(2026, 12, 2), date(2026, 12, 14))
    entries = [
        _entry(date(2026, 12, 3), "a"),
        _entry(date(2026, 12, 9), "a"),
        _entry(date(2026, 12, 5), "a"),
        _entry(date(2026, 12, 4), "b"),
    ]
    assert last_cooks(entries, window) == {"a": date(2026, 12, 9), "b": date(2026, 12, 4)}


def test_last_cooks_ignores_notes_and_dates_outside_the_window() -> None:
    window = (date(2026, 12, 2), date(2026, 12, 14))
    entries = [
        _entry(date(2026, 12, 10), None, "Leftovers: Beef lasagne"),
        _entry(date(2026, 12, 1), "a"),
        _entry(date(2026, 12, 15), "b"),
        _entry(date(2026, 12, 2), "c"),
        _entry(date(2026, 12, 14), "d"),
    ]
    assert last_cooks(entries, window) == {"c": date(2026, 12, 2), "d": date(2026, 12, 14)}


def test_never_cooked_is_allowed_for_any_window() -> None:
    assert is_allowed(None, START, 0)
    assert is_allowed(None, START, 14)


def test_boundary_fourteen_days() -> None:
    assert is_allowed(date(2026, 12, 1), START, 14)
    assert not is_allowed(date(2026, 12, 2), START, 14)
    assert is_allowed(date(2026, 12, 2), date(2026, 12, 16), 14)


def test_same_day_is_blocked() -> None:
    assert not is_allowed(START, START, 14)
    assert not is_allowed(START, START, 1)


def test_one_day_window_allows_the_next_day() -> None:
    assert is_allowed(START, date(2026, 12, 16), 1)


def test_zero_window_blocks_any_earlier_cook() -> None:
    assert not is_allowed(date(2026, 1, 1), START, 0)
