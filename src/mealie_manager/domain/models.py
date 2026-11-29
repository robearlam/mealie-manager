"""Domain vocabulary. Values equal the strings stored in SQLite and used in form fields."""

from enum import StrEnum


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
