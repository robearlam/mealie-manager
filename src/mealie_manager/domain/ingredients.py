"""Ingredient key normalisation (F04). Pure: standard library only."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from mealie_manager.domain.models import IngredientLine

_FRACTIONS = "½¼¾⅓⅔⅛⅜⅝⅞"
_NUMBER = rf"(?:\d+\s+\d+/\d+|\d+/\d+|\d+(?:\.\d+)?\s*[{_FRACTIONS}]?|[{_FRACTIONS}])"
_DASHES = "-" + chr(0x2013)  # hyphen and en dash, for ranges
_RANGE = rf"{_NUMBER}(?:\s*[{_DASHES}]\s*{_NUMBER})?"
_QUANTITY = re.compile(rf"^\s*{_RANGE}\s*")
_UNITS = (
    "tsp|tbsp|teaspoon|tablespoon|cup|oz|ounce|lb|pound|g|gram|kg|ml|l|litre|liter|"
    "pinch|dash|clove|can|tin|package|slice|bunch|sprig|stick"
)
_UNIT_NAME = rf"(?:{_UNITS})(?:es|s)?\.?"
# A "/" ends a unit only when a quantity follows it: "g/1 lb", but not "can/tin".
_UNIT_END = rf"(?=\s|$|/\s*{_NUMBER})"
_UNIT = re.compile(rf"^\s*{_UNIT_NAME}{_UNIT_END}\s*")
# The same amount again after a slash: "/ 1 lb", '/ 1.5"' (ADR-019).
_SECOND_MEASURE = re.compile(rf'^/\s*{_RANGE}(?:\s*(?:{_UNIT_NAME}{_UNIT_END}|")|(?=\s|$))\s*')
_OF = re.compile(r"^of\s+")
_INNERMOST_BRACKETS = re.compile(r"\([^()]*\)")


@dataclass(frozen=True, slots=True)
class IngredientLabel:
    """AI labels for one ingredient key: its canonical name and whether it is perishable (N2)."""

    canonical_name: str
    perishable: bool


def ingredient_key(line: IngredientLine) -> str:
    """Return the key for one ingredient line, or "" when nothing is left (F04)."""
    if line.food_name is not None and line.food_name.strip():
        return line.food_name.strip().lower()
    text = _without_brackets(line.text.lower())
    text, quantities = _QUANTITY.subn("", text, count=1)
    text, units = _UNIT.subn("", text, count=1)
    if units:
        if quantities:
            text = _SECOND_MEASURE.sub("", text, count=1)
        text = _OF.sub("", text.lstrip(), count=1)
    return " ".join(text.split())


def _without_brackets(text: str) -> str:
    """Remove bracket pairs, innermost first; an unmatched bracket stays (PRD 006 C5)."""
    removed = 1
    while removed:
        text, removed = _INNERMOST_BRACKETS.subn(" ", text)
    return text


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


def resolve(
    keys: Iterable[str],
    labels: Mapping[str, IngredientLabel],
    staples: frozenset[str],
) -> dict[str, int]:
    """Name -> weight for the non-staple ingredients of one recipe (C5).

    A classified key is known by its canonical name, an unclassified one by itself. The weight is
    2 when any key resolving to the name is perishable, else 1. A key is dropped when the key or
    its canonical name is a staple. ``staples`` must already be normalised (``staple_set``).
    """
    weights: dict[str, int] = {}
    for key in keys:
        label = labels.get(key)
        name = " ".join(label.canonical_name.lower().split()) if label is not None else ""
        name = name or key
        if key in staples or name in staples:
            continue
        weight = 2 if label is not None and label.perishable else 1
        weights[name] = max(weights.get(name, 1), weight)
    return weights


def ingredient_keys(lines: Iterable[IngredientLine]) -> frozenset[str]:
    """Return the distinct non-empty keys of ``lines`` (F04)."""
    keys = (ingredient_key(line) for line in lines)
    return frozenset(key for key in keys if key)
