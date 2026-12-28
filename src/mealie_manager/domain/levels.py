"""Recipe levels from nutrition figures and the plan's preference points (ADR-029). Pure."""

import re
from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum

# The first number; a comma followed by exactly three digits separates thousands.
_NUMBER = re.compile(r"[0-9]+(?:,[0-9]{3}(?![0-9]))*(?:\.[0-9]+)?")

LOW_CALORIE_MAX = 400
MEDIUM_CALORIE_MAX = 650
MEDIUM_PROTEIN_MIN = 10
HIGH_PROTEIN_MIN = 25


class Level(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Preference(StrEnum):
    LOWER_CALORIE = "lower_calorie"
    HIGHER_PROTEIN = "higher_protein"
    LOWER_COST = "lower_cost"


class LevelSource(StrEnum):
    MEALIE = "mealie"
    AI = "ai"


@dataclass(frozen=True, slots=True)
class MeasureLevel:
    level: Level
    source: LevelSource


@dataclass(frozen=True, slots=True)
class RecipeLevels:
    """A recipe's levels; None means not known."""

    calorie: MeasureLevel | None = None
    protein: MeasureLevel | None = None
    cost: MeasureLevel | None = None


def first_number(text: str | None) -> float | None:
    """The first number in ``text``, or None when it has none."""
    found = _NUMBER.search(text) if text else None
    return None if found is None else float(found.group().replace(",", ""))


def calorie_level(text: str | None) -> Level | None:
    """400 or less is low, up to 650 medium, above that high (F77)."""
    number = first_number(text)
    if number is None:
        return None
    if number <= LOW_CALORIE_MAX:
        return Level.LOW
    return Level.MEDIUM if number <= MEDIUM_CALORIE_MAX else Level.HIGH


def protein_level(text: str | None) -> Level | None:
    """25 g or more is high, 10 g or more medium, below that low (F77)."""
    number = first_number(text)
    if number is None:
        return None
    if number >= HIGH_PROTEIN_MIN:
        return Level.HIGH
    return Level.MEDIUM if number >= MEDIUM_PROTEIN_MIN else Level.LOW


def _from_mealie(level: Level | None) -> MeasureLevel | None:
    return None if level is None else MeasureLevel(level, LevelSource.MEALIE)


def mealie_levels(calories: str | None, protein: str | None) -> RecipeLevels:
    """The levels Mealie's nutrition figures give."""
    return RecipeLevels(
        calorie=_from_mealie(calorie_level(calories)),
        protein=_from_mealie(protein_level(protein)),
    )


def stored_levels(calorie: str | None, protein: str | None) -> RecipeLevels:
    """Levels read back from the recipe cache's level words."""
    return RecipeLevels(
        calorie=_from_mealie(Level(calorie) if calorie else None),
        protein=_from_mealie(Level(protein) if protein else None),
    )


def wanted_level(levels: RecipeLevels, preference: Preference) -> tuple[MeasureLevel | None, Level]:
    """The preference's measure of a recipe, and the level it wants."""
    match preference:
        case Preference.LOWER_CALORIE:
            return levels.calorie, Level.LOW
        case Preference.HIGHER_PROTEIN:
            return levels.protein, Level.HIGH
        case Preference.LOWER_COST:
            return levels.cost, Level.LOW


def preference_points(levels: RecipeLevels, preferences: Collection[Preference]) -> int:
    """Per preference: 2 at the wanted level, 1 at medium or unknown, 0 at the other end (F76)."""
    total = 0
    for preference in preferences:
        measure, best = wanted_level(levels, preference)
        if measure is None or measure.level is Level.MEDIUM:
            total += 1
        elif measure.level is best:
            total += 2
    return total
