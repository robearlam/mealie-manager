"""Ingredient key normalisation (F04). Pure: standard library only."""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from mealie_manager.domain.models import IngredientLine

_FRACTIONS = "½¼¾⅓⅔⅛⅜⅝⅞"
_NUMBER = rf"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?\s*[{_FRACTIONS}]?|[{_FRACTIONS}])"
_DASHES = "-" + chr(0x2013)  # hyphen and en dash, for ranges
_QUANTITY = re.compile(rf"^\s*{_NUMBER}(?:\s*[{_DASHES}]\s*{_NUMBER})?\s*")
_UNITS = (
    "tsp|tbsp|teaspoon|tablespoon|cup|oz|ounce|lb|pound|g|gram|kg|ml|l|litre|liter|"
    "pinch|dash|clove|can|tin|package|slice|bunch|sprig|stick"
)
_UNIT = re.compile(rf"^\s*(?:{_UNITS})(?:es|s)?\.?(?=\s|$)\s*")
_OF = re.compile(r"^of\s+")
_PARENTHETICAL = re.compile(r"\([^)]*\)")


@dataclass(frozen=True, slots=True)
class IngredientLabel:
    """AI labels for one ingredient key: its canonical name and whether it is perishable (N2)."""

    canonical_name: str
    perishable: bool


def ingredient_key(line: IngredientLine) -> str:
    """Return the key for one ingredient line, or "" when nothing is left (F04)."""
    if line.food_name is not None and line.food_name.strip():
        return line.food_name.strip().lower()
    text = _PARENTHETICAL.sub(" ", line.text.lower())
    text = _QUANTITY.sub("", text, count=1)
    stripped = _UNIT.sub("", text, count=1)
    if stripped != text:
        stripped = _OF.sub("", stripped.lstrip(), count=1)
    return " ".join(stripped.split())


def staple_set(names: Iterable[str]) -> frozenset[str]:
    """Normalise staple names like ingredient keys: strip, lowercase, collapse spaces (F04)."""
    normalised = (" ".join(name.lower().split()) for name in names)
    return frozenset(name for name in normalised if name)


def parse_staples(text: str) -> tuple[str, ...]:
    """One staple per line, normalised, without empties or duplicates, in entry order (F04)."""
    seen: dict[str, None] = {}
    for line in text.splitlines():
        name = " ".join(line.lower().split())
        if name:
            seen.setdefault(name, None)
    return tuple(seen)


def ingredient_keys(lines: Iterable[IngredientLine]) -> frozenset[str]:
    """Return the distinct non-empty keys of ``lines`` (F04)."""
    keys = (ingredient_key(line) for line in lines)
    return frozenset(key for key in keys if key)
