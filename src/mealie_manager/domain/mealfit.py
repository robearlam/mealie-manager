"""Which meals a recipe suits: Mealie tags, then the AI label, then every meal (C4). Pure."""

from collections.abc import Iterable, Mapping

from mealie_manager.domain.models import MEAL_ORDER, Meal, Recipe

NOT_A_MEAL = "not a meal"
_ALL_MEALS: frozenset[Meal] = frozenset(MEAL_ORDER)


def _normal(tag: str) -> str:
    return " ".join(tag.lower().split())


def tag_meal_fit(tags: Iterable[str]) -> frozenset[Meal] | None:
    """None when no meal tag is present; empty when ``not a meal`` is (it wins); else the meals."""
    names = {_normal(tag) for tag in tags}
    if NOT_A_MEAL in names:
        return frozenset()
    meals = frozenset(meal for meal in MEAL_ORDER if meal.value in names)
    return meals or None


def effective_meal_fit(
    tag_fit: frozenset[Meal] | None, ai_fit: frozenset[Meal] | None
) -> frozenset[Meal]:
    """Tag fit, else the AI fit, else every meal. An empty set means not a meal."""
    if tag_fit is not None:
        return tag_fit
    if ai_fit is not None:
        return ai_fit
    return _ALL_MEALS


def meal_fit(tags: Iterable[str], classified_fit: frozenset[Meal] | None) -> frozenset[Meal]:
    """The meals a recipe with these tags and this AI label suits (C4)."""
    return effective_meal_fit(tag_meal_fit(tags), classified_fit)


def meal_fits(
    recipes: Iterable[Recipe], classified: Mapping[str, frozenset[Meal]]
) -> dict[str, frozenset[Meal]]:
    """Recipe id -> fit for every recipe; the one place planning and swapping resolve it (C4)."""
    return {recipe.id: meal_fit(recipe.tags, classified.get(recipe.id)) for recipe in recipes}
