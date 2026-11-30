import datetime as dt
import itertools

import pytest

from mealie_manager.domain.ingredients import staple_set
from mealie_manager.domain.models import Meal, Recipe
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.slots import Slot, build_slots


def _recipe(name: str, keys: list[str]) -> Recipe:
    return Recipe(name.lower(), name.lower(), name, None, None, frozenset(keys))


A = _recipe("A", ["chicken", "peppers", "rice", "soy sauce"])
B = _recipe("B", ["chicken", "peppers", "tortillas", "onion"])
C = _recipe("C", ["beef mince", "pasta sheets", "tomato", "cheese"])
D = _recipe("D", ["rice", "peppers", "egg", "soy sauce"])
LIBRARY = [A, B, C, D]


def _slots(count: int) -> tuple[Slot, ...]:
    return build_slots(dt.date(2026, 12, 1), count, [Meal.DINNER])


def _names(outcome: PlanOutcome) -> list[str | None]:
    return [p.recipe.name if p.recipe else None for p in outcome.slots]


def test_staple_set_normalises() -> None:
    assert staple_set([" Salt ", "Black  Pepper", ""]) == {"salt", "black pepper"}


@pytest.mark.parametrize("seed", range(6))
def test_two_slots_choose_a_with_b_or_d(seed: int) -> None:
    outcome = plan_meals(LIBRARY, _slots(2), set(), seed)
    assert set(_names(outcome)) in ({"A", "B"}, {"A", "D"})
    assert (outcome.empties, outcome.distinct, outcome.exhaustive) == (0, 5, True)


@pytest.mark.parametrize("seed", range(4))
def test_three_slots_choose_a_b_d(seed: int) -> None:
    outcome = plan_meals(LIBRARY, _slots(3), set(), seed)
    assert set(_names(outcome)) == {"A", "B", "D"}
    assert outcome.distinct == 7


def test_staples_are_not_counted() -> None:
    salted = [_recipe(r.name, [*r.ingredient_keys, "salt"]) for r in LIBRARY]
    with_staple = plan_meals(salted, _slots(2), {"salt"}, 1)
    assert with_staple.distinct == 5
    assert set(_names(with_staple)) in ({"A", "B"}, {"A", "D"})


def test_multiword_staple_is_ignored() -> None:
    only = _recipe("P", ["black pepper", "rice"])
    assert plan_meals([only], _slots(1), staple_set(["Black  Pepper"]), 0).distinct == 1


def test_fewer_empties_beat_fewer_ingredients() -> None:
    small = _recipe("Small", ["x"])
    big = _recipe("Big", ["p", "q", "r"])
    outcome = plan_meals([small, big], _slots(2), set(), 0)
    assert (outcome.empties, outcome.distinct) == (0, 4)


def test_surplus_slots_are_empty_and_recipes_not_repeated() -> None:
    outcome = plan_meals([A, B], _slots(3), set(), 0)
    assert outcome.empties == 1
    cooked = [n for n in _names(outcome) if n]
    assert sorted(cooked) == ["A", "B"]


def test_empty_library_gives_all_empty() -> None:
    outcome = plan_meals([], _slots(3), set(), 0)
    assert _names(outcome) == [None, None, None]
    assert (outcome.empties, outcome.distinct, outcome.exhaustive) == (3, 0, True)


def test_one_day_one_recipe() -> None:
    assert _names(plan_meals([A], _slots(1), set(), 0)) == ["A"]


def test_slots_keep_input_order() -> None:
    slots = _slots(3)
    outcome = plan_meals(LIBRARY, slots, set(), 0)
    assert tuple(p.slot for p in outcome.slots) == slots


def test_same_seed_same_outcome_regardless_of_library_order() -> None:
    first = plan_meals(LIBRARY, _slots(2), set(), 5)
    second = plan_meals(list(reversed(LIBRARY)), _slots(2), set(), 5)
    assert first == second


def test_every_seed_returns_a_brute_force_optimum() -> None:
    lib = [
        _recipe(n, ks)
        for n, ks in [
            ("A", ["a", "b"]),
            ("B", ["a", "c"]),
            ("C", ["b", "c"]),
            ("D", ["d"]),
            ("E", ["e"]),
        ]
    ]
    slots = _slots(2)

    def cost(pair: tuple[Recipe, ...]) -> int:
        return len(frozenset().union(*(r.ingredient_keys for r in pair)))

    pairs = list(itertools.permutations(lib, 2))
    best = min(cost(p) for p in pairs)
    optima = {tuple(r.name for r in p) for p in pairs if cost(p) == best}
    seen = set()
    for seed in range(20):
        got = tuple(n for n in _names(plan_meals(lib, slots, set(), seed)) if n)
        assert got in optima
        seen.add(got)
    assert len(seen) > 1


def test_node_budget_stops_after_first_dive() -> None:
    outcome = plan_meals(LIBRARY, _slots(3), set(), 0, max_nodes=1)
    assert len(outcome.slots) == 3
    assert not outcome.exhaustive
    assert all(p.recipe for p in outcome.slots)


def test_time_budget_stops_after_first_dive() -> None:
    ticks = iter([0.0] + [100.0] * 1000)
    outcome = plan_meals(LIBRARY, _slots(3), set(), 0, monotonic=lambda: next(ticks))
    assert len(outcome.slots) == 3
    assert not outcome.exhaustive
