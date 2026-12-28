import datetime as dt
import random
import time

import pytest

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


@pytest.mark.parametrize(
    ("servings", "leftovers"), [(None, LeftoverMode.NONE), (4, LeftoverMode.SAME_MEAL)]
)
def test_500_recipes_with_preference_points_under_ten_seconds(
    servings: int | None, leftovers: LeftoverMode
) -> None:
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]
    recipes = [
        Recipe(
            f"r{n}",
            f"r{n}",
            f"Recipe {n}",
            servings,
            None,
            frozenset(rng.sample(pool, rng.randint(5, 10))),
        )
        for n in range(500)
    ]
    points = {recipe.id: rng.randint(0, 2) for recipe in recipes}
    slots = build_slots(dt.date(2026, 12, 1), 7, [Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER])

    started = time.perf_counter()
    outcome = plan_meals(recipes, slots, {"salt"}, 1, people=2, leftovers=leftovers, points=points)
    elapsed = time.perf_counter() - started

    assert elapsed < 10
    assert outcome.empties == 0


@pytest.mark.parametrize(
    ("large_points", "small_points", "expected"),
    # 14 cooks or leftovers at 2 points each; then 13 cooks of 3 and a last one of 4.
    [(2, 2, 28), (4, 3, 43)],
)
def test_14_dinners_with_leftovers_reach_the_most_preference_points(
    large_points: int, small_points: int, expected: int
) -> None:
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]
    recipes = [
        Recipe(
            f"r{n}",
            f"r{n}",
            f"Recipe {n}",
            4 if n % 2 == 0 else 2,
            None,
            frozenset(rng.sample(pool, rng.randint(5, 10))),
        )
        for n in range(200)
    ]
    points = {r.id: large_points if r.servings == 4 else small_points for r in recipes}
    slots = build_slots(dt.date(2026, 12, 1), 14, [Meal.DINNER])

    outcome = plan_meals(
        recipes,
        slots,
        {"salt"},
        1,
        people=2,
        leftovers=LeftoverMode.SAME_MEAL,
        points=points,
        monotonic=lambda: 0.0,
        max_nodes=20_000,
    )

    assert outcome.points == expected
    assert outcome.empties == 0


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
