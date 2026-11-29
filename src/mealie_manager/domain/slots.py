"""Plan slots: one per (day, meal). Pure."""

import datetime as dt
from collections.abc import Iterable
from dataclasses import dataclass

from mealie_manager.domain.models import MEAL_ORDER, Meal


@dataclass(frozen=True, slots=True)
class Slot:
    date: dt.date
    meal: Meal


def build_slots(start: dt.date, days: int, meals: Iterable[Meal]) -> tuple[Slot, ...]:
    """Return the slots in date order, then breakfast, lunch, dinner order (F03)."""
    chosen = set(meals)
    ordered = [meal for meal in MEAL_ORDER if meal in chosen]
    return tuple(
        Slot(start + dt.timedelta(days=offset), meal) for offset in range(days) for meal in ordered
    )
