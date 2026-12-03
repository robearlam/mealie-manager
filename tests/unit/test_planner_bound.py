"""A complete search is as good as brute force when labels merge raw names (ADR-019)."""

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from mealie_manager.domain.ingredients import IngredientLabel, resolve
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import PlanOutcome, leftover_portions, plan_meals
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.slots import Slot, build_slots, leftover_target
from mealie_manager.domain.variety import is_allowed

START = date(2026, 11, 30)
PEOPLE = 2
BASES = ("a", "b", "c", "d", "e")
SHAPES: tuple[tuple[int, tuple[Meal, ...]], ...] = (
    (1, (Meal.DINNER,)),
    (2, (Meal.DINNER,)),
    (3, (Meal.DINNER,)),
    (4, (Meal.DINNER,)),
    (1, (Meal.LUNCH, Meal.DINNER)),
    (2, (Meal.LUNCH, Meal.DINNER)),
    (1, (Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER)),
)

Assignment = tuple[tuple[SlotKind, str | None], ...]
Key = tuple[int, int, int]  # (empties, avoided, -reuse): smaller is better


@dataclass(frozen=True)
class Case:
    recipes: list[Recipe]
    slots: tuple[Slot, ...]
    labels: dict[str, IngredientLabel]
    leftovers: LeftoverMode
    avoid: frozenset[str]
    no_repeat_days: int
    last_cooked: dict[str, date]
    meal_fit: dict[str, frozenset[Meal]]


def _case(number: int) -> Case:
    rng = random.Random(number)  # noqa: S311 - seeded test data, not security
    raw = [key for base in BASES for key in (base, f"fresh {base}")]
    labels = {f"fresh {base}": IngredientLabel(base, rng.random() < 0.8) for base in BASES}
    recipes = [
        Recipe(
            id=f"r{i}",
            slug=f"r{i}",
            name=f"r{i}",
            servings=rng.choice((None, 2, 4)),
            org_url=None,
            ingredient_keys=frozenset(rng.sample(raw, rng.randint(1, 4))),
        )
        for i in range(rng.randint(2, 5))
    ]
    days, meals = rng.choice(SHAPES)
    ids = [recipe.id for recipe in recipes]
    return Case(
        recipes=recipes,
        slots=build_slots(START, days, meals),
        labels=labels,
        leftovers=rng.choice(tuple(LeftoverMode)),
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


def _brute_force(case: Case, resolved: Mapping[str, dict[str, int]]) -> dict[Assignment, Key]:
    """Every plan in the search space with its key, found without any pruning."""
    weights = name_weights(resolved.values())
    positions = {(slot.date, slot.meal): i for i, slot in enumerate(case.slots)}
    leaves: dict[Assignment, Key] = {}

    def walk(
        done: list[tuple[SlotKind, str | None]],
        claims: Mapping[int, str],
        cooked_on: Mapping[str, date],
    ) -> None:
        depth = len(done)
        if depth == len(case.slots):
            leaves[tuple(done)] = _key(done, resolved, weights, case.avoid)
            return
        slot = case.slots[depth]
        if depth in claims:
            walk([*done, (SlotKind.LEFTOVER, claims[depth])], claims, cooked_on)
            return
        candidates = [
            recipe
            for recipe in case.recipes
            if slot.meal in case.meal_fit.get(recipe.id, frozenset(Meal))
            and is_allowed(cooked_on.get(recipe.id), slot.date, case.no_repeat_days)
        ]
        if not candidates:
            walk([*done, (SlotKind.EMPTY, None)], claims, cooked_on)
            return
        for recipe in candidates:
            claimed = dict(claims)
            target = leftover_target(slot.date, slot.meal, case.leftovers)
            if target in positions and leftover_portions(recipe.servings, PEOPLE) >= PEOPLE:
                claimed.setdefault(positions[target], recipe.id)
            walk(
                [*done, (SlotKind.RECIPE, recipe.id)],
                claimed,
                {**cooked_on, recipe.id: slot.date},
            )

    walk([], {}, case.last_cooked)
    return leaves


def _key(
    assignment: Sequence[tuple[SlotKind, str | None]],
    resolved: Mapping[str, dict[str, int]],
    weights: Mapping[str, int],
    avoid: frozenset[str],
) -> Key:
    cooked = [i for kind, i in assignment if kind is SlotKind.RECIPE and i is not None]
    empties = sum(1 for kind, _ in assignment if kind is SlotKind.EMPTY)
    avoided = sum(1 for i in cooked if i in avoid)
    return empties, avoided, -reuse_score([resolved[i] for i in cooked], weights)


def _plan(case: Case, seed: int) -> PlanOutcome:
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
    )


def test_complete_plans_match_a_brute_force_best() -> None:
    for number in range(3000):
        case = _case(number)
        resolved = {
            recipe.id: resolve(sorted(recipe.ingredient_keys), case.labels, frozenset())
            for recipe in case.recipes
        }
        leaves = _brute_force(case, resolved)
        best = min(leaves.values())

        outcome = _plan(case, number)

        assert outcome.exhaustive, f"case {number}"
        assert (outcome.empties, outcome.avoided, -outcome.reuse) == best, f"case {number}"
        assignment = tuple(
            (planned.kind, None if planned.recipe is None else planned.recipe.id)
            for planned in outcome.slots
        )
        assert leaves.get(assignment) == best, f"case {number}"
