import datetime as dt
import itertools
import random

import pytest

from mealie_manager.domain.ingredients import IngredientLabel, resolve
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.slots import Slot, build_slots

START = dt.date(2026, 12, 1)


def _recipe(name: str, keys: list[str], servings: int | None = None) -> Recipe:
    return Recipe(name.lower(), name.lower(), name, servings, None, frozenset(keys))


def _slots(count: int) -> tuple[Slot, ...]:
    return build_slots(START, count, [Meal.DINNER])


def _cooked(outcome: PlanOutcome) -> set[str]:
    return {p.recipe.name for p in outcome.slots if p.recipe and p.kind is SlotKind.RECIPE}


@pytest.mark.parametrize("seed", range(4))
def test_canonical_names_make_e_and_f_share(seed: int) -> None:
    e = _recipe("E", ["2 chicken breasts, diced", "rice"])
    f = _recipe("F", ["chicken breast", "broccoli"])
    g = _recipe("G", ["lentils", "carrot"])
    h = _recipe("H", ["tofu", "noodles"])
    labels = {
        "2 chicken breasts, diced": IngredientLabel("chicken breast", True),
        "chicken breast": IngredientLabel("chicken breast", True),
    }
    outcome = plan_meals([e, f, g, h], _slots(2), set(), seed, labels=labels)
    assert _cooked(outcome) == {"E", "F"}
    assert outcome.reuse == 2


def test_without_labels_unparsed_variants_gain_nothing() -> None:
    e = _recipe("E", ["2 chicken breasts, diced", "rice"])
    f = _recipe("F", ["chicken breast", "broccoli"])
    outcome = plan_meals([e, f], _slots(2), set(), 1)
    assert outcome.empties == 0
    assert outcome.reuse == 0


A = _recipe("A", ["chicken", "peppers", "rice", "soy sauce"])
B = _recipe("B", ["chicken", "peppers", "tortillas", "onion"])
C = _recipe("C", ["beef mince", "pasta sheets", "tomato", "cheese"])
D = _recipe("D", ["rice", "peppers", "egg", "soy sauce"])
PERISHABLE = {
    "chicken": IngredientLabel("chicken", True),
    "peppers": IngredientLabel("peppers", True),
}


@pytest.mark.parametrize("seed", range(8))
def test_perishables_tie_between_a_d_and_a_b(seed: int) -> None:
    outcome = plan_meals([A, B, C, D], _slots(2), set(), seed, labels=PERISHABLE)
    assert _cooked(outcome) in ({"A", "D"}, {"A", "B"})
    assert outcome.reuse == 4


def test_three_slots_with_perishables_score_eight() -> None:
    outcome = plan_meals([A, B, C, D], _slots(3), set(), 0, labels=PERISHABLE)
    assert _cooked(outcome) == {"A", "B", "D"}
    assert outcome.reuse == 8


def test_large_overlap_beats_small_recipes() -> None:
    shared = ["salmon", "spinach", "cream", "dill"]
    x = _recipe("X", [*shared, *[f"x{i}" for i in range(6)]])
    y = _recipe("Y", [*shared, *[f"y{i}" for i in range(8)]])
    p = _recipe("P", ["p1", "p2", "p3"])
    q = _recipe("Q", ["q1", "q2", "q3"])
    labels = {name: IngredientLabel(name, True) for name in shared}
    outcome = plan_meals([p, q, x, y], _slots(2), set(), 3, labels=labels)
    assert _cooked(outcome) == {"X", "Y"}
    assert outcome.reuse == 8


def test_leftover_slots_add_nothing() -> None:
    library = [_recipe(r.name, sorted(r.ingredient_keys), servings=4) for r in (A, B, C, D)]
    outcome = plan_meals(library, _slots(4), set(), 1, people=2, leftovers=LeftoverMode.SAME_MEAL)
    assert _cooked(outcome) == {"A", "D"}
    assert sum(1 for p in outcome.slots if p.kind is SlotKind.LEFTOVER) == 2
    assert outcome.reuse == 3


def test_a_recipe_cooked_twice_counts_twice() -> None:
    outcome = plan_meals([A], _slots(2), set(), 0, no_repeat_days=1)
    assert [p.recipe.name for p in outcome.slots if p.recipe] == ["A", "A"]
    assert outcome.reuse == 4


def test_exhaustive_on_small_inputs_and_not_at_one_node() -> None:
    assert plan_meals([A, B, C, D], _slots(3), set(), 0).exhaustive
    assert not plan_meals([A, B, C, D], _slots(3), set(), 0, max_nodes=1).exhaustive


def test_an_unfit_high_reuse_recipe_is_not_used() -> None:
    fit = {"a": frozenset({Meal.BREAKFAST}), "d": frozenset({Meal.BREAKFAST})}
    outcome = plan_meals([A, B, C, D], _slots(2), set(), 0, meal_fit=fit)
    assert "A" not in _cooked(outcome)
    assert "D" not in _cooked(outcome)


@pytest.mark.parametrize("seed", range(6))
def test_outcome_reuse_matches_reuse_score_and_the_brute_force_optimum(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311 - seeded test data, not security
    pool = [f"k{i}" for i in range(8)]
    library = [_recipe(f"R{i}", rng.sample(pool, 3)) for i in range(5)]
    labels = {key: IngredientLabel(key, rng.random() < 0.4) for key in pool[:4]}
    outcome = plan_meals(library, _slots(3), set(), seed, labels=labels)
    resolved = {r.id: resolve(sorted(r.ingredient_keys), labels, frozenset()) for r in library}
    weights = name_weights(resolved.values())
    cooked = [resolved[p.recipe.id] for p in outcome.slots if p.recipe]
    assert outcome.reuse == reuse_score(cooked, weights)
    best = max(
        reuse_score([resolved[r.id] for r in combo], weights)
        for combo in itertools.permutations(library, 3)
    )
    assert outcome.reuse == best
