from datetime import date

from mealie_manager.domain.models import Meal
from mealie_manager.domain.slots import Slot, build_slots


def test_slots_are_in_date_then_meal_order() -> None:
    slots = build_slots(date(2026, 12, 1), 2, [Meal.DINNER, Meal.BREAKFAST])
    assert slots == (
        Slot(date(2026, 12, 1), Meal.BREAKFAST),
        Slot(date(2026, 12, 1), Meal.DINNER),
        Slot(date(2026, 12, 2), Meal.BREAKFAST),
        Slot(date(2026, 12, 2), Meal.DINNER),
    )


def test_one_day_one_meal() -> None:
    assert build_slots(date(2026, 12, 31), 1, [Meal.LUNCH]) == (
        Slot(date(2026, 12, 31), Meal.LUNCH),
    )


def test_fourteen_days_crosses_month_end() -> None:
    slots = build_slots(date(2026, 12, 25), 14, list(Meal))
    assert len(slots) == 42
    assert slots[-1] == Slot(date(2027, 1, 7), Meal.DINNER)


def test_no_meals_gives_no_slots() -> None:
    assert build_slots(date(2026, 12, 1), 3, []) == ()
