"""Meals already in Mealie count for reuse and no-repeat, and fill no slot (F82, ADR-032)."""

import random
from datetime import date, timedelta

import pytest

from mealie_manager.domain.ingredients import resolve
from mealie_manager.domain.models import Meal, Recipe, SlotKind
from mealie_manager.domain.planner import PlanOutcome, leftover_portions, plan_meals
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.slots import build_slots, leftover_target
from mealie_manager.domain.variety import is_allowed
from tests.unit.test_planner_bound import PEOPLE, START, Assignment, Case, _case
from tests.unit.test_planner_points import _points

Counted = list[tuple[str, date]]
CountedKey = tuple[int, int, int, int]  # (empties, avoided, -points, -reuse): smaller is better


def _recipe(recipe_id: str, *ingredients: str) -> Recipe:
    return Recipe(recipe_id, recipe_id, recipe_id, None, None, frozenset(ingredients))


SALAD = _recipe("salad", "chicken", "lettuce", "tomato")
SOUP = _recipe("soup", "lentils", "carrot", "onion")
STIR_FRY = _recipe("stir-fry", "chicken", "peppers", "rice")
DINNERS = build_slots(START, 5, [Meal.DINNER])


def _names(outcome: PlanOutcome) -> list[str | None]:
    return [None if slot.recipe is None else slot.recipe.name for slot in outcome.slots]


@pytest.mark.parametrize("seed", range(8))
def test_counted_ingredients_decide_between_otherwise_equal_recipes(seed: int) -> None:
    lunch = build_slots(START, 1, [Meal.LUNCH])
    counted = [("stir-fry", START)]

    outcome = plan_meals(
        [SALAD, SOUP, STIR_FRY],
        lunch,
        set(),
        seed,
        counted=counted,
        meal_fit={"stir-fry": frozenset()},
    )

    assert _names(outcome) == ["salad"]
    assert outcome.reuse == 1


def test_a_counted_meal_blocks_the_slots_before_and_after_it() -> None:
    counted = [("salad", START + timedelta(days=2))]

    outcome = plan_meals([SALAD], DINNERS, set(), 1, no_repeat_days=2, counted=counted)

    assert _names(outcome) == ["salad", None, None, None, "salad"]


def test_no_repeat_zero_blocks_nothing() -> None:
    lunch = build_slots(START, 1, [Meal.LUNCH])

    outcome = plan_meals(
        [SALAD], lunch, set(), 1, no_repeat_days=0, counted=[("salad", START + timedelta(days=1))]
    )

    assert _names(outcome) == ["salad"]


def _plan(case: Case, seed: int, points: dict[str, int] | None, counted: Counted) -> PlanOutcome:
    return plan_meals(
        case.recipes,
        case.slots,
        frozenset(),
        seed,
        no_repeat_days=case.no_repeat_days,
        last_cooked=case.last_cooked,
        monotonic=lambda: 0.0,
        people=PEOPLE,
        leftovers=case.leftovers,
        meal_fit=case.meal_fit,
        labels=case.labels,
        avoid_recipe_ids=case.avoid,
        points=points,
        counted=counted,
    )


def test_no_counted_meals_leave_the_plan_and_the_search_unchanged() -> None:
    for number in range(3000):
        case = _case(number)
        without = _plan(case, number, None, [])

        outcome = _plan(case, number, None, [("unknown", START)])

        assert outcome.slots == without.slots, f"case {number}"
        assert (outcome.reuse, outcome.nodes) == (without.reuse, without.nodes)


def _random_counted(case: Case, number: int) -> Counted:
    """Up to four meals dated in and around the plan; a recipe may be counted twice."""
    rng = random.Random(f"counted {number}")  # noqa: S311 - seeded test data, not security
    ids = [recipe.id for recipe in case.recipes]
    return [
        (rng.choice(ids), START + timedelta(days=rng.randint(-2, 5)))
        for _ in range(rng.randint(1, 4))
    ]


def _brute_force(
    case: Case, counted: Counted, points: dict[str, int]
) -> dict[Assignment, CountedKey]:
    """Every plan in the search space with its key, blocking candidates by date distance."""
    resolved = {
        recipe.id: resolve(sorted(recipe.ingredient_keys), case.labels, frozenset())
        for recipe in case.recipes
    }
    weights = name_weights(resolved.values())
    positions = {(slot.date, slot.meal): i for i, slot in enumerate(case.slots)}
    n = case.no_repeat_days
    leaves: dict[Assignment, CountedKey] = {}

    def near(recipe_id: str, day: date) -> bool:
        return n > 0 and any(
            other == recipe_id and abs((day - when).days) < n for other, when in counted
        )

    def walk(done: Assignment, claims: dict[int, str], cooked_on: dict[str, date]) -> None:
        depth = len(done)
        if depth == len(case.slots):
            cooked = [i for kind, i in done if kind is SlotKind.RECIPE and i is not None]
            names = [resolved[i] for i in [*(i for i, _ in counted), *cooked]]
            leaves[done] = (
                sum(1 for kind, _ in done if kind is SlotKind.EMPTY),
                sum(1 for i in cooked if i in case.avoid),
                -sum(points[i] for i in cooked),
                -reuse_score(names, weights),
            )
            return
        slot = case.slots[depth]
        if depth in claims:
            walk((*done, (SlotKind.LEFTOVER, claims[depth])), claims, cooked_on)
            return
        candidates = [
            recipe
            for recipe in case.recipes
            if slot.meal in case.meal_fit.get(recipe.id, frozenset(Meal))
            and is_allowed(cooked_on.get(recipe.id), slot.date, n)
            and not near(recipe.id, slot.date)
        ]
        if not candidates:
            walk((*done, (SlotKind.EMPTY, None)), claims, cooked_on)
            return
        for recipe in candidates:
            claimed = dict(claims)
            target = leftover_target(slot.date, slot.meal, case.leftovers)
            if target in positions and leftover_portions(recipe.servings, PEOPLE) >= PEOPLE:
                claimed.setdefault(positions[target], recipe.id)
            walk(
                (*done, (SlotKind.RECIPE, recipe.id)),
                claimed,
                {**cooked_on, recipe.id: slot.date},
            )

    walk((), {}, dict(case.last_cooked))
    return leaves


@pytest.mark.parametrize("with_points", [False, True], ids=["reuse", "points"])
def test_complete_plans_with_counted_meals_match_a_brute_force_best(with_points: bool) -> None:
    for number in range(3000):
        case = _case(number)
        counted = _random_counted(case, number)
        points = _points(case, number) if with_points else {r.id: 0 for r in case.recipes}
        leaves = _brute_force(case, counted, points)
        best = min(leaves.values())

        outcome = _plan(case, number, points if with_points else None, counted)

        assert outcome.exhaustive, f"case {number}"
        found = (outcome.empties, outcome.avoided, -outcome.points, -outcome.reuse)
        assert found == best, f"case {number}"
        assignment = tuple(
            (planned.kind, None if planned.recipe is None else planned.recipe.id)
            for planned in outcome.slots
        )
        assert leaves.get(assignment) == best, f"case {number}"
