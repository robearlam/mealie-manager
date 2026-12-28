from mealie_manager.domain.reuse import name_weights, reuse_score, reuse_with_each

A = {"chicken", "peppers", "rice", "soy sauce"}
B = {"chicken", "peppers", "tortillas", "onion"}
D = {"rice", "peppers", "egg", "soy sauce"}
PERISHABLE = {"chicken": 2, "peppers": 2}


def test_name_weights_take_the_max_across_recipes() -> None:
    assert name_weights([{"a": 1, "b": 2}, {"a": 2}]) == {"a": 2, "b": 2}


def test_scores_without_ai() -> None:
    assert reuse_score([A, D], {}) == 3
    assert reuse_score([A, B], {}) == 2
    assert reuse_score([A, B, D], {}) == 5


def test_scores_with_perishables() -> None:
    assert reuse_score([A, D], PERISHABLE) == 4
    assert reuse_score([A, B], PERISHABLE) == 4
    assert reuse_score([A, B, D], PERISHABLE) == 8


def test_the_same_recipe_twice_counts_twice() -> None:
    assert reuse_score([{"a", "b"}, {"a", "b"}], {}) == 2


def test_empty_and_single_score_zero() -> None:
    assert reuse_score([], {}) == 0
    assert reuse_score([A], PERISHABLE) == 0


def test_reuse_with_each_adds_one_candidate_to_the_others() -> None:
    assert reuse_with_each([A], {"b": B, "d": D}, PERISHABLE) == {"b": 4, "d": 4}
    assert reuse_with_each([], {"b": B}, PERISHABLE) == {"b": 0}


def test_large_overlap_beats_small_recipes() -> None:
    shared = {"salmon": 2, "spinach": 2, "cream": 2, "dill": 2}
    x = set(shared) | {f"x{i}" for i in range(6)}
    y = set(shared) | {f"y{i}" for i in range(8)}
    assert reuse_score([x, y], shared) == 8
    assert reuse_score([{"p1", "p2", "p3"}, {"q1", "q2", "q3"}], shared) == 0
