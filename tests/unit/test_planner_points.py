"""Preference points rank above reuse, and a complete search matches brute force (ADR-029)."""

import random
from datetime import timedelta

from mealie_manager.domain.ingredients import resolve
from mealie_manager.domain.models import Meal, SlotKind
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.pointsbound import PointsBound
from mealie_manager.domain.reuse import name_weights, reuse_score
from tests.unit.test_planner_bound import PEOPLE, START, Assignment, Case, _brute_force, _case

PointsKey = tuple[int, int, int, int]  # (empties, avoided, -points, -reuse): smaller is better


def _points(case: Case, number: int) -> dict[str, int]:
    rng = random.Random(f"points {number}")  # noqa: S311 - seeded test data, not security
    return {recipe.id: rng.randint(0, 6) for recipe in case.recipes}


def _plan(case: Case, seed: int, points: dict[str, int] | None) -> PlanOutcome:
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
    )


def _resolved(case: Case) -> dict[str, dict[str, int]]:
    return {
        recipe.id: resolve(sorted(recipe.ingredient_keys), case.labels, frozenset())
        for recipe in case.recipes
    }


def _key(
    case: Case,
    assignment: Assignment,
    points: dict[str, int],
    resolved: dict[str, dict[str, int]],
) -> PointsKey:
    cooked = [i for kind, i in assignment if kind is SlotKind.RECIPE and i is not None]
    return (
        sum(1 for kind, _ in assignment if kind is SlotKind.EMPTY),
        sum(1 for i in cooked if i in case.avoid),
        -sum(points[i] for i in cooked),
        -reuse_score([resolved[i] for i in cooked], name_weights(resolved.values())),
    )


def test_complete_plans_with_points_match_a_brute_force_best() -> None:
    for number in range(3000):
        case = _case(number)
        points = _points(case, number)
        resolved = _resolved(case)
        leaves = {
            assignment: _key(case, assignment, points, resolved)
            for assignment in _brute_force(case, resolved)
        }
        best = min(leaves.values())

        outcome = _plan(case, number, points)

        assert outcome.exhaustive, f"case {number}"
        found = (outcome.empties, outcome.avoided, -outcome.points, -outcome.reuse)
        assert found == best, f"case {number}"
        assignment = tuple(
            (planned.kind, None if planned.recipe is None else planned.recipe.id)
            for planned in outcome.slots
        )
        assert leaves.get(assignment) == best, f"case {number}"


def test_no_points_leave_the_plan_and_the_search_unchanged() -> None:
    for number in range(500):
        case = _case(number)
        without = _plan(case, number, None)

        for points in ({}, {recipe.id: 0 for recipe in case.recipes}):
            outcome = _plan(case, number, points)

            assert outcome.slots == without.slots, f"case {number}"
            assert (outcome.reuse, outcome.nodes) == (without.reuse, without.nodes)
            assert outcome.points == 0


def test_bound_caps_cooks_by_the_no_repeat_window_and_history() -> None:
    dates = [START + timedelta(days=offset) for offset in range(3)]
    meals = [Meal.DINNER] * 3
    fits = [frozenset(Meal)]

    free = PointsBound([2], fits, [None], dates, meals, 1)
    once = PointsBound([2], fits, [None], dates, meals, 0)
    blocked = PointsBound([2], fits, [START - timedelta(days=1)], dates, meals, 0)

    assert (free.upper(0), once.upper(0), blocked.upper(0)) == (6, 2, 0)


def test_bound_tracks_uses_and_claimed_slots_and_undoes_them() -> None:
    dates = [START, START + timedelta(days=1)]
    meals = [Meal.DINNER] * 2
    bound = PointsBound([3, 1], [frozenset(Meal)] * 2, [None, None], dates, meals, 0)

    assert bound.upper(0) == 4
    bound.use(0)
    assert bound.upper(1) == 1
    bound.claim(Meal.DINNER)
    assert bound.upper(1) == 0
    bound.unclaim(Meal.DINNER)
    bound.release(0)
    assert bound.upper(0) == 4
