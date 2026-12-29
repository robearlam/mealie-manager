"""Domain vocabulary. Values equal the strings stored in SQLite and used in form fields."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum

from mealie_manager.domain.levels import Preference, RecipeLevels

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


MEAL_ORDER: tuple[Meal, ...] = (Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER)


@dataclass(frozen=True, slots=True)
class RecipeLabels:
    """What classification says about one recipe; no meals means it is not a meal."""

    meals: frozenset[Meal]
    levels: RecipeLevels = field(default_factory=RecipeLevels)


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


class SuggestionStatus(StrEnum):
    PENDING = "pending"
    APPROVED = "approved"
    DENIED = "denied"
    AUTO_IMPORTED = "auto_imported"


class SiteRuleKind(StrEnum):
    ALLOW = "allow"
    DENY = "deny"


class Placement(StrEnum):
    FILL = "fill"
    SWAP = "swap"
    NONE = "none"


@dataclass(frozen=True, slots=True)
class RecipeSummary:
    """One row of Mealie's paged recipe list."""

    id: str
    slug: str
    name: str
    date_updated: str | None
    tags: frozenset[str] = frozenset()  # lower-cased tag and category names


@dataclass(frozen=True, slots=True)
class RecipePage:
    items: tuple[RecipeSummary, ...]
    page: int
    total_pages: int
    skipped: int = 0  # list entries the client dropped as malformed


@dataclass(frozen=True, slots=True)
class IngredientLine:
    """An ingredient as Mealie stores it: the parsed food name (if any) and the text."""

    food_name: str | None
    text: str


@dataclass(frozen=True, slots=True)
class NamedRef:
    """A Mealie food or unit; the parser may name one that has no id yet."""

    name: str
    id: str | None = None


@dataclass(frozen=True, slots=True)
class ParsedIngredient:
    """One result of Mealie's ingredient parser (ADR-021)."""

    quantity: float
    unit: NamedRef | None
    food: NamedRef | None
    note: str


@dataclass(frozen=True, slots=True)
class IngredientUpdate:
    """One recipe line to rewrite: its position, the text that was parsed and the result."""

    index: int
    text: str
    parsed: ParsedIngredient


@dataclass(frozen=True, slots=True)
class Nutrition:
    """Mealie's nutrition figures as text; they are turned into levels and never stored."""

    calories: str | None = None
    protein: str | None = None


@dataclass(frozen=True, slots=True)
class ScrapePreview:
    """What Mealie's test-scrape found at a URL; nothing was written."""

    name: str
    ingredients: tuple[IngredientLine, ...]
    servings: int | None
    url: str
    nutrition: Nutrition = Nutrition()


@dataclass(frozen=True, slots=True)
class RecipeDetail:
    id: str
    slug: str
    name: str
    servings: int | None
    org_url: str | None
    date_updated: str | None
    ingredients: tuple[IngredientLine, ...]
    tags: frozenset[str] = frozenset()  # lower-cased tag and category names
    nutrition: Nutrition = Nutrition()


@dataclass(frozen=True, slots=True)
class Recipe:
    """A library recipe as the planner reads it."""

    id: str
    slug: str
    name: str
    servings: int | None
    org_url: str | None
    ingredient_keys: frozenset[str]
    tags: frozenset[str] = frozenset()
    levels: RecipeLevels = field(default_factory=RecipeLevels)


@dataclass(frozen=True, slots=True)
class RecipeToClassify:
    """What a classification request carries per recipe: id, name and sorted ingredient keys.

    Recipe text beyond this is never sent or kept (N2).
    """

    id: str
    name: str
    ingredient_keys: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PlanDescription:
    """What the AI read from a plan description: unchecked values by form field, and whether it
    asked for something the form cannot express (F81)."""

    settings: Mapping[str, object]
    unsupported: bool


@dataclass(frozen=True, slots=True)
class ModelInfo:
    """One model a key can list: its id, created time (epoch seconds, if given), and whether it
    can generate content (ADR-014)."""

    id: str
    created: int | None
    generates_content: bool


@dataclass(frozen=True, slots=True)
class MealplanEntry:
    """One entry of Mealie's meal plan; ``recipe_id`` is None for notes."""

    date: date
    entry_type: str
    recipe_id: str | None
    title: str | None


@dataclass(frozen=True, slots=True)
class CountedMeal:
    """A recipe already in Mealie's meal plan on a plan date; ``meal`` is its entry type."""

    date: date
    meal: str
    recipe_id: str
    name: str


@dataclass(frozen=True, slots=True)
class ShoppingList:
    """A Mealie shopping list as created by the save (F10)."""

    id: str
    name: str


@dataclass(frozen=True, slots=True)
class PlanRequest:
    """A validated plan form (F03). ``seed`` is None until the service draws one."""

    start: date
    days: int
    people: int
    meals: tuple[Meal, ...]
    leftovers: LeftoverMode
    seed: int | None
    preferences: tuple[Preference, ...] = ()
    reuse_existing: bool = False
