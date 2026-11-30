import datetime as dt
import random
import time

from mealie_manager.domain.models import LeftoverMode, Meal, Recipe
from mealie_manager.domain.planner import plan_meals
from mealie_manager.domain.slots import build_slots


def test_500_recipes_seven_days_three_meals_under_ten_seconds() -> None:
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]
    recipes = [
        Recipe(
            f"r{n}",
            f"r{n}",
            f"Recipe {n}",
            None,
            None,
            frozenset(rng.sample(pool, rng.randint(5, 10))),
        )
        for n in range(500)
    ]
    slots = build_slots(dt.date(2026, 12, 1), 7, [Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER])
    assert len(slots) == 21

    started = time.perf_counter()
    outcome = plan_meals(recipes, slots, {"salt"}, 1)
    elapsed = time.perf_counter() - started

    assert elapsed < 10
    assert outcome.empties == 0
    assert len({p.recipe.id for p in outcome.slots if p.recipe}) == 21


def test_500_recipes_with_same_meal_leftovers_under_ten_seconds() -> None:
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]
    recipes = [
        Recipe(
            f"r{n}",
            f"r{n}",
            f"Recipe {n}",
            4,
            None,
            frozenset(rng.sample(pool, rng.randint(5, 10))),
        )
        for n in range(500)
    ]
    slots = build_slots(dt.date(2026, 12, 1), 7, [Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER])

    started = time.perf_counter()
    outcome = plan_meals(recipes, slots, {"salt"}, 1, people=2, leftovers=LeftoverMode.SAME_MEAL)
    elapsed = time.perf_counter() - started

    assert elapsed < 10
    assert outcome.empties == 0
