"""Preference points rank above reuse, and a complete search matches brute force (ADR-029)."""

import random
from collections.abc import Sequence
from dataclasses import replace
from datetime import date, timedelta

from mealie_manager.domain.ingredients import resolve
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.pointsbound import PointsBound
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.slots import build_slots
from tests.unit.test_planner_bound import (
    BASES,
    PEOPLE,
    START,
    Assignment,
    Case,
    _brute_force,
    _case,
)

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


LONGER_SHAPES: tuple[tuple[int, tuple[Meal, ...], LeftoverMode], ...] = (
    (5, (Meal.DINNER,), LeftoverMode.SAME_MEAL),
    (6, (Meal.DINNER,), LeftoverMode.SAME_MEAL),
    (3, (Meal.LUNCH, Meal.DINNER), LeftoverMode.NEXT_DAY_LUNCH),
    (2, (Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER), LeftoverMode.NEXT_DAY_LUNCH),
)


def _longer_case(number: int) -> Case:
    """A case with leftovers over more slots than ``_case`` makes, and fewer recipes."""
    rng = random.Random(f"longer {number}")  # noqa: S311 - seeded test data, not security
    days, meals, leftovers = LONGER_SHAPES[number % len(LONGER_SHAPES)]
    raw = [key for base in BASES for key in (base, f"fresh {base}")]
    recipes = [
        Recipe(
            id=f"r{i}",
            slug=f"r{i}",
            name=f"r{i}",
            servings=rng.choice((None, 2, 4, 4)),
            org_url=None,
            ingredient_keys=frozenset(rng.sample(raw, rng.randint(1, 4))),
        )
        for i in range(rng.randint(3, 4))
    ]
    ids = [recipe.id for recipe in recipes]
    return replace(
        _case(number),
        recipes=recipes,
        slots=build_slots(START, days, meals),
        leftovers=leftovers,
        avoid=frozenset(i for i in ids if rng.random() < 0.2),
        no_repeat_days=rng.choice((0, 1, 2)),
        last_cooked={
            i: START - timedelta(days=rng.randint(1, 2)) for i in ids if rng.random() < 0.2
        },
        meal_fit={
            i: frozenset(meal for meal in meals if rng.random() < 0.6)
            for i in ids
            if rng.random() < 0.3
        },
    )


def test_longer_leftover_plans_with_points_match_a_brute_force_best() -> None:
    for number in range(600):
        case = _longer_case(number)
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


def _dinner_bound(
    slots: int,
    points: Sequence[int],
    claimers: Sequence[bool] | None = None,
    *,
    last_cook: Sequence[date | None] | None = None,
    no_repeat_days: int = 0,
) -> PointsBound:
    """Consecutive dinners with same-meal leftover targets."""
    return PointsBound(
        points,
        [frozenset(Meal)] * len(points),
        last_cook if last_cook is not None else [None] * len(points),
        [START + timedelta(days=offset) for offset in range(slots)],
        [Meal.DINNER] * slots,
        no_repeat_days,
        targets=[*range(1, slots), -1],
        claimers=claimers,
    )


def test_bound_counts_claiming_cooks_as_two_slots_except_where_no_target_is_open() -> None:
    four = _dinner_bound(4, [2] * 4, [True] * 4)
    five = _dinner_bound(5, [2] * 5, [True] * 5)

    # One cook for the last slot, then half the points per slot, rounded down.
    assert (four.upper(0), five.upper(0)) == (5, 6)


def test_bound_uses_plain_cooks_at_full_points() -> None:
    mixed = _dinner_bound(4, [2] * 8, [True] * 4 + [False] * 4)
    no_claimer = _dinner_bound(4, [2] * 4)

    assert (mixed.upper(0), no_claimer.upper(0)) == (8, 8)


def test_bound_counts_other_meals_claimers_as_one_slot_in_their_meal() -> None:
    breakfast = frozenset({Meal.BREAKFAST})
    dinner = frozenset({Meal.DINNER})
    bound = PointsBound(
        [2, 2, 2],
        [breakfast, breakfast, dinner],
        [None] * 3,
        [START, START, START + timedelta(days=1)],
        [Meal.BREAKFAST, Meal.DINNER, Meal.LUNCH],
        0,
        targets=[2, 2, -1],
        claimers=[True] * 3,
    )

    assert bound.upper(0) == 4


def test_bound_outlook_reports_a_short_target_meal_and_what_the_target_could_earn() -> None:
    cooked: list[date | None] = [None] * 4
    plenty = _dinner_bound(4, [3, 1, 0, 0], last_cook=cooked)
    short = _dinner_bound(4, [3, 1])

    assert (plenty.target_outlook(0, 1), short.target_outlook(0, 1)) == ((False, 3), (True, 3))
    cooked[0] = START  # as the search does when it cooks
    plenty.use(0)
    assert plenty.target_outlook(0, 1) == (False, 1)
    short.claim(3)
    assert short.target_outlook(0, 1) == (False, 3)


def test_bound_outlook_earns_only_what_the_window_allows_on_the_target_date() -> None:
    cooked = [START - timedelta(days=1), None, None, None]
    bound = _dinner_bound(4, [3, 1, 0, 0], last_cook=cooked, no_repeat_days=3)

    # The 3-point recipe is allowed again on the third date, not on the second.
    assert (bound.target_outlook(0, 1)[1], bound.target_outlook(0, 2)[1]) == (1, 3)


def test_bound_outlook_earns_nothing_where_no_recipe_suits_the_target_meal() -> None:
    bound = PointsBound(
        [2],
        [frozenset({Meal.DINNER})],
        [None],
        [START, START + timedelta(days=1)],
        [Meal.DINNER, Meal.LUNCH],
        0,
    )

    assert bound.target_outlook(0, 1) == (True, 0)


def test_bound_restores_its_value_after_unclaim() -> None:
    bound = _dinner_bound(4, [2] * 4, [True] * 4)

    bound.claim(3)
    assert bound.upper(0) == 4
    bound.unclaim(3)
    assert bound.upper(0) == 5


def test_bound_caps_cooks_by_the_no_repeat_window_and_history() -> None:
    dates = [START + timedelta(days=offset) for offset in range(3)]
    meals = [Meal.DINNER] * 3
    fits = [frozenset(Meal)]

    free = PointsBound([2], fits, [None], dates, meals, 1)
    once = PointsBound([2], fits, [None], dates, meals, 0)
    blocked = PointsBound([2], fits, [START - timedelta(days=1)], dates, meals, 0)

    assert (free.upper(0), once.upper(0), blocked.upper(0)) == (6, 2, 0)


def test_a_blocked_day_lowers_the_bound() -> None:
    dates = [START + timedelta(days=offset) for offset in range(3)]
    meals = [Meal.DINNER] * 3
    fits = [frozenset(Meal)]

    bound = PointsBound([2], fits, [None], dates, meals, 1, blocked=[frozenset({dates[1]})])

    assert bound.upper(0) == 4
    assert bound.target_outlook(0, 1)[1] == 0


def test_bound_tracks_uses_and_claimed_slots_and_undoes_them() -> None:
    dates = [START, START + timedelta(days=1)]
    meals = [Meal.DINNER] * 2
    bound = PointsBound([3, 1], [frozenset(Meal)] * 2, [None, None], dates, meals, 0)

    assert bound.upper(0) == 4
    bound.use(0)
    assert bound.upper(1) == 1
    bound.claim(1)
    assert bound.upper(1) == 0
    bound.unclaim(1)
    bound.release(0)
    assert bound.upper(0) == 4
