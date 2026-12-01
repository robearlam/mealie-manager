import datetime as dt
import itertools

import pytest

from mealie_manager.domain.models import Meal, Recipe
from mealie_manager.domain.planner import PlanOutcome, plan_meals
from mealie_manager.domain.reuse import reuse_score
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


@pytest.mark.parametrize("seed", range(6))
def test_two_slots_choose_a_with_d(seed: int) -> None:
    outcome = plan_meals(LIBRARY, _slots(2), set(), seed)
    assert set(_names(outcome)) == {"A", "D"}
    assert (outcome.empties, outcome.reuse, outcome.exhaustive) == (0, 3, True)


@pytest.mark.parametrize("seed", range(4))
def test_three_slots_choose_a_b_d(seed: int) -> None:
    outcome = plan_meals(LIBRARY, _slots(3), set(), seed)
    assert set(_names(outcome)) == {"A", "B", "D"}
    assert outcome.reuse == 5


def test_staples_are_not_counted() -> None:
    salted = [_recipe(r.name, [*r.ingredient_keys, "salt"]) for r in LIBRARY]
    with_staple = plan_meals(salted, _slots(2), {"salt"}, 1)
    assert with_staple.reuse == 3
    assert set(_names(with_staple)) == {"A", "D"}


def test_raw_and_normalised_staples_give_the_same_outcome() -> None:
    salted = [_recipe(r.name, [*r.ingredient_keys, "salt"]) for r in LIBRARY]
    raw = plan_meals(salted, _slots(2), [" Salt "], 1)
    assert raw == plan_meals(salted, _slots(2), {"salt"}, 1)
    assert raw.reuse == 3


def test_multiword_staple_is_ignored() -> None:
    only = _recipe("P", ["black pepper", "rice"])
    raw = plan_meals([only], _slots(1), ["Black  Pepper"], 0)
    assert raw.reuse == 0
    assert raw == plan_meals([only], _slots(1), {"black pepper"}, 0)


def test_fewer_empties_beat_more_reuse() -> None:
    small = _recipe("Small", ["x"])
    big = _recipe("Big", ["p", "q", "r"])
    outcome = plan_meals([small, big], _slots(2), set(), 0)
    assert (outcome.empties, outcome.reuse) == (0, 0)


def test_surplus_slots_are_empty_and_recipes_not_repeated() -> None:
    outcome = plan_meals([A, B], _slots(3), set(), 0)
    assert outcome.empties == 1
    cooked = [n for n in _names(outcome) if n]
    assert sorted(cooked) == ["A", "B"]


def test_empty_library_gives_all_empty() -> None:
    outcome = plan_meals([], _slots(3), set(), 0)
    assert _names(outcome) == [None, None, None]
    assert (outcome.empties, outcome.reuse, outcome.exhaustive) == (3, 0, True)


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

    def score(pair: tuple[Recipe, ...]) -> int:
        return reuse_score([r.ingredient_keys for r in pair], {})

    pairs = list(itertools.permutations(lib, 2))
    best = max(score(p) for p in pairs)
    optima = {tuple(r.name for r in p) for p in pairs if score(p) == best}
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


# -- no-repeat window (F12) ---------------------------------------------------------------


def _dates(outcome: PlanOutcome, name: str) -> list[dt.date]:
    return [p.slot.date for p in outcome.slots if p.recipe is not None and p.recipe.name == name]


@pytest.mark.parametrize("seed", range(6))
def test_zero_window_without_history_matches_the_old_call(seed: int) -> None:
    plain = plan_meals(LIBRARY, _slots(3), set(), seed)
    explicit = plan_meals(LIBRARY, _slots(3), set(), seed, no_repeat_days=0, last_cooked={})
    assert _names(plain) == _names(explicit)
    assert (plain.empties, plain.reuse) == (explicit.empties, explicit.reuse)


def test_seven_day_window_spaces_every_recipe_in_a_fourteen_day_plan() -> None:
    library = [_recipe(f"R{i}", [f"k{i}"]) for i in range(7)]
    outcome = plan_meals(library, _slots(14), set(), 5, no_repeat_days=7)
    assert outcome.empties == 0
    for recipe in library:
        for earlier, later in itertools.pairwise(_dates(outcome, recipe.name)):
            assert (later - earlier).days >= 7


def test_seven_day_window_with_three_recipes_leaves_the_rest_empty() -> None:
    library = [_recipe(f"R{i}", [f"k{i}"]) for i in range(3)]
    outcome = plan_meals(library, _slots(14), set(), 2, no_repeat_days=7)
    # Each recipe fits at most twice in 14 days (day d and d+7).
    assert outcome.empties == 8
    for recipe in library:
        for earlier, later in itertools.pairwise(_dates(outcome, recipe.name)):
            assert (later - earlier).days >= 7


def test_one_day_window_allows_the_same_recipe_on_consecutive_days() -> None:
    outcome = plan_meals([A], _slots(3), set(), 0, no_repeat_days=1)
    assert _names(outcome) == ["A", "A", "A"]


@pytest.mark.parametrize("days", [0, 1, 14])
def test_two_meals_on_one_day_never_use_one_recipe_twice(days: int) -> None:
    slots = build_slots(dt.date(2026, 12, 1), 1, [Meal.LUNCH, Meal.DINNER])
    outcome = plan_meals([A], slots, set(), 0, no_repeat_days=days)
    assert _names(outcome) == ["A", None]


def test_zero_window_cooks_each_recipe_at_most_once() -> None:
    outcome = plan_meals([A, B, C], _slots(5), set(), 3, no_repeat_days=0)
    assert outcome.empties == 2
    assert sorted(name for name in _names(outcome) if name) == ["A", "B", "C"]


@pytest.mark.parametrize("seed", range(4))
def test_history_blocks_a_recipe_and_another_is_taken(seed: int) -> None:
    cheap = _recipe("Cheap", ["x"])
    mid = _recipe("Mid", ["y", "z"])
    dear = _recipe("Dear", ["p", "q", "r"])
    last = {"cheap": dt.date(2026, 11, 25)}
    outcome = plan_meals(
        [cheap, mid, dear], _slots(1), set(), seed, no_repeat_days=14, last_cooked=last
    )
    # One slot gives no reuse, so any allowed recipe ties; the blocked one is never used.
    assert _names(outcome)[0] in ("Mid", "Dear")
    assert outcome.reuse == 0


def test_history_still_maximises_reuse_over_allowed_recipes() -> None:
    blocked = _recipe("Blocked", ["x", "y"])
    q = _recipe("Q", ["q", "r"])
    r = _recipe("R", ["q", "s"])
    s = _recipe("S", ["t", "u", "v"])
    last = {"blocked": dt.date(2026, 11, 30)}
    outcome = plan_meals(
        [blocked, q, r, s], _slots(2), set(), 4, no_repeat_days=14, last_cooked=last
    )
    assert sorted(n for n in _names(outcome) if n) == ["Q", "R"]
    assert (outcome.empties, outcome.reuse) == (0, 1)


def test_recipes_all_blocked_by_history_leave_every_slot_empty() -> None:
    last = {r.id: dt.date(2026, 11, 30) for r in LIBRARY}
    outcome = plan_meals(LIBRARY, _slots(3), set(), 0, no_repeat_days=14, last_cooked=last)
    assert _names(outcome) == [None, None, None]
    assert (outcome.empties, outcome.reuse) == (3, 0)


def test_history_blocks_only_for_days_inside_the_window() -> None:
    last = {"a": dt.date(2026, 12, 1)}
    outcome = plan_meals([A], _slots(16), set(), 0, no_repeat_days=14, last_cooked=last)
    # Blocked until 2026-12-15 (14 days after 12-01), then allowed once.
    assert [p.slot.date for p in outcome.slots if p.recipe] == [dt.date(2026, 12, 15)]


def test_history_for_unknown_recipes_is_ignored() -> None:
    last = {"gone": dt.date(2026, 11, 30)}
    outcome = plan_meals([A], _slots(1), set(), 0, no_repeat_days=14, last_cooked=last)
    assert _names(outcome) == ["A"]


# -- avoid set (F25, C6) ------------------------------------------------------------------

E = _recipe("E", ["lamb", "mint"])
F = _recipe("F", ["salmon", "dill"])


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_avoid_list_yields_to_fewer_empties(seed: int) -> None:
    outcome = plan_meals(LIBRARY, _slots(3), set(), seed, avoid_recipe_ids={"a", "b", "d"})
    names = {n for n in _names(outcome) if n}
    assert "C" in names
    assert len(names & {"A", "B", "D"}) == 2
    assert outcome.empties == 0
    assert outcome.avoided == 2


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_avoid_list_picks_the_other_recipes_when_enough(seed: int) -> None:
    outcome = plan_meals([*LIBRARY, E, F], _slots(3), set(), seed, avoid_recipe_ids={"a", "b", "d"})
    assert set(_names(outcome)) == {"C", "E", "F"}
    assert outcome.avoided == 0


def test_avoid_list_may_repeat_when_nothing_else() -> None:
    outcome = plan_meals([A, B, D], _slots(3), set(), 1, avoid_recipe_ids={"a", "b", "d"})
    assert set(_names(outcome)) == {"A", "B", "D"}
    assert (outcome.empties, outcome.avoided) == (0, 3)


def test_avoidance_outranks_reuse() -> None:
    outcome = plan_meals([A, D, F], _slots(2), set(), 1, avoid_recipe_ids={"a"})
    assert set(_names(outcome)) == {"D", "F"}
    assert (outcome.avoided, outcome.reuse) == (0, 0)


def test_reuse_decides_among_equal_avoidance() -> None:
    outcome = plan_meals(LIBRARY, _slots(2), set(), 1, avoid_recipe_ids={"c"})
    assert set(_names(outcome)) == {"A", "D"}
    assert (outcome.avoided, outcome.reuse) == (0, 3)


@pytest.mark.parametrize("seed", range(4))
def test_empty_avoid_set_changes_nothing(seed: int) -> None:
    plain = plan_meals(LIBRARY, _slots(3), set(), seed)
    with_empty = plan_meals(LIBRARY, _slots(3), set(), seed, avoid_recipe_ids=())
    assert plain == with_empty
    assert plain.avoided == 0


def test_avoid_respects_variety_and_meal_fit() -> None:
    last = {"b": dt.date(2026, 11, 30)}
    lunch_only = {"c": frozenset({Meal.LUNCH})}
    outcome = plan_meals(
        LIBRARY,
        _slots(3),
        set(),
        2,
        no_repeat_days=14,
        last_cooked=last,
        meal_fit=lunch_only,
        avoid_recipe_ids={"a"},
    )
    # B is blocked by history and C does not suit dinner, so only A and D remain.
    assert sorted(n for n in _names(outcome) if n) == ["A", "D"]
    assert outcome.empties == 1


def test_avoid_objective_is_lexicographic_optimum() -> None:
    lib = [
        _recipe(n, ks)
        for n, ks in [
            ("A", ["a", "b"]),
            ("B", ["a", "c"]),
            ("C", ["b", "c"]),
            ("D", ["a", "d"]),
            ("E", ["e"]),
        ]
    ]
    avoid = {"a", "d"}
    slots = _slots(3)

    def objective(trio: tuple[Recipe, ...]) -> tuple[int, int]:
        avoided = sum(r.id in avoid for r in trio)
        return (avoided, -reuse_score([r.ingredient_keys for r in trio], {}))

    trios = list(itertools.permutations(lib, 3))
    best = min(objective(t) for t in trios)
    optima = {tuple(r.name for r in t) for t in trios if objective(t) == best}
    for seed in range(12):
        outcome = plan_meals(lib, slots, set(), seed, avoid_recipe_ids=avoid)
        assert tuple(n for n in _names(outcome) if n) in optima
        assert (outcome.avoided, -outcome.reuse) == best
