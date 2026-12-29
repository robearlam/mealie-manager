"""Meals already in Mealie that a plan counts but does not fill (ADR-032). Pure."""

from collections.abc import Iterable, Sequence

from mealie_manager.domain.models import MEAL_ORDER, CountedMeal, MealplanEntry, Recipe
from mealie_manager.domain.slots import Slot

_MEAL_RANK = {meal.value: rank for rank, meal in enumerate(MEAL_ORDER)}


def _order(meal: CountedMeal) -> tuple[object, int, str, str, str]:
    rank = _MEAL_RANK.get(meal.meal, len(_MEAL_RANK))
    return meal.date, rank, meal.meal, meal.name, meal.recipe_id


def counted_meals(
    entries: Iterable[MealplanEntry], recipes: Iterable[Recipe], slots: Sequence[Slot]
) -> tuple[CountedMeal, ...]:
    """The library recipes Mealie already has on the plan's dates, outside its slots (F82).

    Ordered by date, breakfast, lunch, dinner, other entry types by name, then recipe name.
    """
    names = {recipe.id: recipe.name for recipe in recipes}
    dates = {slot.date for slot in slots}
    planned = {(slot.date, slot.meal.value) for slot in slots}
    found = [
        CountedMeal(entry.date, entry.entry_type, entry.recipe_id, names[entry.recipe_id])
        for entry in entries
        if entry.recipe_id is not None
        and entry.recipe_id in names
        and entry.date in dates
        and (entry.date, entry.entry_type) not in planned
    ]
    return tuple(sorted(found, key=_order))
