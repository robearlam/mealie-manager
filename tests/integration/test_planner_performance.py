import datetime as dt
import random
import time
from collections.abc import Sequence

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


@pytest.mark.parametrize(
    ("lunch_recipes", "large_points", "small_points", "empties", "points"),
    [
        # No lunch recipe: 13 dinners feed the next lunch, and only the first lunch is empty.
        (0, 2, 2, 1, 28),
        # A few lunch recipes, too few for 14 lunches: leftovers fill the rest.
        (3, 2, 2, 0, 28),
        # Lunch recipes earn nothing, so leftovers cost no points: every dinner earns 2.
        (20, 2, 1, 0, 28),
    ],
)
def test_14_days_with_next_day_lunch_claim_the_lunches_that_would_be_wasted(
    lunch_recipes: int, large_points: int, small_points: int, empties: int, points: int
) -> None:
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]

    def recipe(recipe_id: str, servings: int) -> Recipe:
        ingredients = frozenset(rng.sample(pool, rng.randint(5, 10)))
        return Recipe(recipe_id, recipe_id, recipe_id, servings, None, ingredients)

    dinners = [recipe(f"d{n}", 4 if n % 2 == 0 else 2) for n in range(200)]
    lunches = [recipe(f"l{n}", 2) for n in range(lunch_recipes)]
    meal_fit = {r.id: frozenset({Meal.DINNER}) for r in dinners}
    meal_fit |= {r.id: frozenset({Meal.LUNCH}) for r in lunches}
    slots = build_slots(dt.date(2026, 12, 1), 14, [Meal.LUNCH, Meal.DINNER])

    outcome = plan_meals(
        dinners + lunches,
        slots,
        {"salt"},
        1,
        people=2,
        leftovers=LeftoverMode.NEXT_DAY_LUNCH,
        meal_fit=meal_fit,
        points={r.id: large_points if r.servings == 4 else small_points for r in dinners},
        monotonic=lambda: 0.0,
        max_nodes=20_000,
    )

    assert (outcome.empties, outcome.points) == (empties, points)


def _fortnight_plan(
    library: Sequence[tuple[tuple[Meal, ...], int, int, int]],
    meals: tuple[Meal, ...],
    leftovers: LeftoverMode,
    no_repeat_days: int,
) -> tuple[int, int]:
    """(empties, points) over 14 days; ``library`` rows are (meals, count, servings, points)."""
    rng = random.Random(0)  # noqa: S311 - fixed seed for a synthetic library
    pool = [f"ingredient {n}" for n in range(150)]
    recipes: list[Recipe] = []
    meal_fit: dict[str, frozenset[Meal]] = {}
    points: dict[str, int] = {}
    for fits, count, servings, value in library:
        for _ in range(count):
            recipe_id = f"r{len(recipes):03}"
            ingredients = frozenset(rng.sample(pool, rng.randint(5, 10)))
            recipes.append(Recipe(recipe_id, recipe_id, recipe_id, servings, None, ingredients))
            meal_fit[recipe_id] = frozenset(fits)
            points[recipe_id] = value

    outcome = plan_meals(
        recipes,
        build_slots(dt.date(2026, 12, 1), 14, meals),
        {"salt"},
        1,
        people=2,
        leftovers=leftovers,
        no_repeat_days=no_repeat_days,
        meal_fit=meal_fit,
        points=points,
        monotonic=lambda: 0.0,
        max_nodes=20_000,
    )
    return outcome.empties, outcome.points


def test_breakfast_leaves_the_lunch_to_a_dinner_that_feeds_it_for_no_points() -> None:
    library = [
        ((Meal.BREAKFAST,), 20, 2, 2),
        ((Meal.BREAKFAST,), 20, 4, 0),
        ((Meal.DINNER,), 200, 4, 2),
    ]
    meals = (Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER)

    # Every breakfast and dinner earns 2; only the first lunch is empty.
    assert _fortnight_plan(library, meals, LeftoverMode.NEXT_DAY_LUNCH, 14) == (1, 56)


def test_a_window_shorter_than_the_plan_leaves_no_lunch_empty() -> None:
    library = [
        ((Meal.LUNCH,), 3, 2, 3),
        ((Meal.DINNER,), 100, 4, 3),
        ((Meal.DINNER,), 100, 2, 2),
    ]

    empties, _ = _fortnight_plan(library, (Meal.LUNCH, Meal.DINNER), LeftoverMode.NEXT_DAY_LUNCH, 7)

    assert empties == 0


def test_a_shortage_of_breakfasts_costs_no_dinner_points() -> None:
    library = [
        ((Meal.BREAKFAST,), 3, 2, 0),
        ((Meal.DINNER,), 14, 2, 2),
        ((Meal.DINNER,), 6, 4, 0),
    ]
    meals = (Meal.BREAKFAST, Meal.DINNER)

    # Dinner leftovers fill no breakfast: 14 dinners earn 2 each.
    assert _fortnight_plan(library, meals, LeftoverMode.SAME_MEAL, 14) == (11, 28)


def test_no_breakfast_recipe_costs_no_lunch_or_dinner_points() -> None:
    library = [
        ((Meal.LUNCH, Meal.DINNER), 20, 2, 2),
        ((Meal.LUNCH, Meal.DINNER), 10, 4, 0),
    ]
    meals = (Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER)

    # Every 2-point recipe is cooked; only the 14 breakfasts are empty.
    assert _fortnight_plan(library, meals, LeftoverMode.NEXT_DAY_LUNCH, 14) == (14, 40)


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
