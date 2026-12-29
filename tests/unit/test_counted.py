"""Which entries of Mealie's meal plan a plan counts (F82, ADR-032)."""

from datetime import date, timedelta

from mealie_manager.domain.counted import counted_meals
from mealie_manager.domain.models import CountedMeal, Meal, MealplanEntry, Recipe
from mealie_manager.domain.slots import build_slots

START = date(2026, 12, 28)
NEXT = START + timedelta(days=1)
SLOTS = build_slots(START, 2, [Meal.LUNCH])


def _recipe(recipe_id: str, name: str) -> Recipe:
    return Recipe(recipe_id, recipe_id, name, None, None, frozenset())


RECIPES = [_recipe("s", "Stir-fry"), _recipe("a", "Apple pie")]


def _entry(day: date, meal: str, recipe_id: str | None = "s") -> MealplanEntry:
    return MealplanEntry(day, meal, recipe_id, None if recipe_id else "A note")


def _counted(*entries: MealplanEntry) -> tuple[CountedMeal, ...]:
    return counted_meals(entries, RECIPES, SLOTS)


def test_a_recipe_entry_on_a_plan_date_is_counted_with_the_library_name() -> None:
    assert _counted(_entry(NEXT, "dinner")) == (CountedMeal(NEXT, "dinner", "s", "Stir-fry"),)


def test_notes_and_unknown_recipes_are_not_counted() -> None:
    assert _counted(_entry(START, "dinner", None), _entry(START, "dinner", "gone")) == ()


def test_entries_outside_the_plan_dates_are_not_counted() -> None:
    before = _entry(START - timedelta(days=1), "dinner")
    after = _entry(NEXT + timedelta(days=1), "dinner")

    assert _counted(before, after) == ()


def test_an_entry_in_a_slot_being_planned_is_not_counted_but_another_meal_is() -> None:
    found = _counted(_entry(START, "lunch"), _entry(START, "breakfast"), _entry(NEXT, "side"))

    assert [(meal.date, meal.meal) for meal in found] == [(START, "breakfast"), (NEXT, "side")]


def test_the_same_recipe_twice_is_two_counted_meals() -> None:
    assert len(_counted(_entry(START, "dinner"), _entry(NEXT, "dinner"))) == 2


def test_the_order_is_date_then_meal_then_other_types_then_name() -> None:
    found = _counted(
        _entry(NEXT, "breakfast"),
        _entry(START, "snack"),
        _entry(START, "side"),
        _entry(START, "dinner"),
        _entry(START, "dinner", "a"),
        _entry(START, "breakfast"),
    )

    assert [(meal.date, meal.meal, meal.name) for meal in found] == [
        (START, "breakfast", "Stir-fry"),
        (START, "dinner", "Apple pie"),
        (START, "dinner", "Stir-fry"),
        (START, "side", "Stir-fry"),
        (START, "snack", "Stir-fry"),
        (NEXT, "breakfast", "Stir-fry"),
    ]
