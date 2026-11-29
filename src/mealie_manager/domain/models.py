"""Domain vocabulary. Values equal the strings stored in SQLite and used in form fields."""

import re
from dataclasses import dataclass
from enum import StrEnum

_MAJOR = re.compile(r"^v?(\d+)(?:\.|$)")


@dataclass(frozen=True, slots=True)
class MealieAbout:
    """What Mealie reports about itself."""

    version: str


def major_version(version: str) -> int | None:
    """Return the major number of ``v2.8.0`` or ``2.8.0``; None when it cannot be parsed."""
    match = _MAJOR.match(version.strip())
    return int(match.group(1)) if match else None


class Meal(StrEnum):
    BREAKFAST = "breakfast"
    LUNCH = "lunch"
    DINNER = "dinner"


class LeftoverMode(StrEnum):
    NEXT_DAY_LUNCH = "next_day_lunch"
    SAME_MEAL = "same_meal"
    NONE = "none"


class SlotKind(StrEnum):
    RECIPE = "recipe"
    LEFTOVER = "leftover"
    EMPTY = "empty"


class PlanStatus(StrEnum):
    DRAFT = "draft"
    SAVED = "saved"
    PARTIAL = "partial"


class SaveStatus(StrEnum):
    PENDING = "pending"
    SAVED = "saved"
    FAILED = "failed"
