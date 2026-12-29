import ast
from collections.abc import Collection, Mapping
from datetime import date, timedelta
from pathlib import Path

from mealie_manager.domain import suggestions
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.ingredients import IngredientLabel, resolve
from mealie_manager.domain.insights import plan_insights
from mealie_manager.domain.models import Meal, Placement, SlotKind
from mealie_manager.domain.reuse import name_weights, reuse_score
from mealie_manager.domain.suggestions import (
    PlacementChoice,
    SuggestionFit,
    place,
    placement_fits,
    shared_ingredients,
)

D1, D2, D3, D4 = (date(2026, 12, 1) + timedelta(days=i) for i in range(4))
ALL = frozenset(Meal)


def names(*keys: str) -> dict[str, int]:
    return dict.fromkeys(keys, 1)


def recipe(day: date, rid: str, meal: str = "dinner") -> SlotState:
    return SlotState(day, meal, SlotKind.RECIPE, recipe_id=rid, recipe_name=rid)


def empty(day: date, meal: str = "dinner") -> SlotState:
    return SlotState(day, meal, SlotKind.EMPTY)


def leftover(day: date, source: date, rid: str, meal: str = "lunch") -> SlotState:
    return SlotState(day, meal, SlotKind.LEFTOVER, recipe_id=rid, source=(source, "dinner"))


RESOLVED: dict[str, Mapping[str, int]] = {
    "a": names("x", "y"),
    "b": names("y", "z"),
    "c": names("p", "q", "r"),
}


def run(
    sugg: Mapping[str, int],
    slots: list[SlotState],
    cooks: tuple[date, ...] = (),
    n: int = 0,
    resolved: Mapping[str, Mapping[str, int]] = RESOLVED,
    meals: frozenset[Meal] = ALL,
    locked: Collection[tuple[date, str]] = (),
    points: Mapping[str, int] | None = None,
    worth: int = 0,
) -> PlacementChoice:
    fit = SuggestionFit(sugg, meals, worth)
    return place(fit, slots, resolved, cooks, n, locked=locked, points=points)


def test_module_imports_only_stdlib_and_domain() -> None:
    tree = ast.parse(Path(suggestions.__file__).read_text())
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append(node.module)
    allowed_std = {"collections.abc", "dataclasses", "datetime"}
    for name in found:
        if name.startswith("mealie_manager"):
            assert name.startswith("mealie_manager.domain")
        else:
            assert name in allowed_std


def test_one_empty_slot_is_filled() -> None:
    assert run(names("x"), [empty(D1)]) == PlacementChoice(Placement.FILL, (D1, "dinner"))


def test_empty_slot_beats_a_better_swap() -> None:
    assert run(names("p"), [recipe(D1, "c"), empty(D2)]).kind is Placement.FILL


def test_earlier_of_two_empties_is_filled() -> None:
    assert run(names("x"), [empty(D2), empty(D1)]).slot == (D1, "dinner")


def test_blocked_earlier_empty_falls_to_later() -> None:
    result = run(names("x"), [empty(D1), empty(D4)], cooks=(D1,), n=3)
    assert result == PlacementChoice(Placement.FILL, (D4, "dinner"))


def test_swap_target_is_where_reuse_rises_most() -> None:
    # A shares nothing with C; the suggestion shares rice/peppers/soy sauce with A.
    resolved = {
        "a": names("chicken", "peppers", "rice", "soy sauce"),
        "c": names("beef", "pasta", "tomato", "cheese"),
    }
    slots = [recipe(D1, "a"), recipe(D2, "c")]
    result = run(names("rice", "peppers", "egg", "soy sauce"), slots, resolved=resolved)
    assert result == PlacementChoice(Placement.SWAP, (D2, "dinner"))


def test_equal_score_is_none() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b")]  # reuse 1 (y)
    assert run(names("y", "w"), slots).kind is Placement.NONE


def test_no_overlap_at_all_is_none() -> None:
    assert run(names("m", "n", "o"), [recipe(D1, "a")]).kind is Placement.NONE


def test_tie_between_equal_swaps_takes_earlier() -> None:
    resolved = {"a": names("u1"), "b": names("u2"), "c": names("x", "y")}
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    # replacing a or b with {x} reuses x with c; replacing c loses nothing and gains nothing
    assert run(names("x"), slots, resolved=resolved).slot == (D1, "dinner")


def test_later_slot_with_higher_score_wins() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    # current reuse 1 (y). Swapping c for {x,y,z}: x,y,z used twice or more -> higher
    assert run(names("x", "y", "z"), slots).slot == (D3, "dinner")


def test_blocked_best_swap_falls_to_next_best() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    # a cook on D3 blocks D2 and D3 (n=2); D1 is the only target and still raises reuse
    result = run(names("y", "z"), slots, cooks=(D3,), n=2)
    assert result.slot == (D1, "dinner")


def test_only_leftovers_and_blocked_empty_is_none() -> None:
    slots = [leftover(D2, D1, "a"), empty(D3)]
    assert run(names("x"), slots, cooks=(D3,), n=2) == PlacementChoice(Placement.NONE, None)


def test_leftover_is_not_a_target_and_adds_nothing() -> None:
    slots = [recipe(D1, "a"), leftover(D1, D1, "a"), recipe(D2, "c")]
    result = run(names("x", "y"), slots)
    assert result.slot == (D2, "dinner")


def test_no_slots_and_only_leftovers_are_none() -> None:
    assert run(names("x"), []).kind is Placement.NONE
    assert run(names("x"), [leftover(D2, D1, "a")]).kind is Placement.NONE


def test_perishable_weight_changes_the_winning_slot() -> None:
    labels = {"z": IngredientLabel("z", True)}
    resolved = {
        "a": resolve({"x", "u"}, labels, frozenset()),
        "b": resolve({"z", "v"}, labels, frozenset()),
    }
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "a")]
    suggestion = resolve({"z", "x"}, labels, frozenset())
    # replacing b (z, v) with (z, x): x reused with a twice, z unshared -> picks slot b?
    # replacing a (D1) with (z, x): z shared with b (weight 2), x shared with a (weight 1) -> 3
    # replacing b: x shared with both a slots (2), z lost sharing -> 2
    result = run(suggestion, slots, resolved=resolved)
    assert result == PlacementChoice(Placement.SWAP, (D1, "dinner"))


def test_zero_days_without_cooks_is_allowed() -> None:
    assert run(names("x"), [empty(D1)], n=0).kind is Placement.FILL
    assert run(names("x", "y"), [recipe(D1, "c"), recipe(D2, "a")], n=0).kind is Placement.SWAP


def test_zero_days_with_a_cook_is_blocked() -> None:
    result = run(names("x"), [empty(D1), recipe(D2, "c")], cooks=(D4,), n=0)
    assert result.kind is Placement.NONE


def test_cooks_block_before_and_after() -> None:
    slots = [empty(D2)]
    assert run(names("x"), slots, cooks=(D1,), n=3).kind is Placement.NONE
    assert run(names("x"), slots, cooks=(D3,), n=3).kind is Placement.NONE
    assert run(names("x"), slots, cooks=(D4 + timedelta(days=5),), n=3).kind is Placement.FILL


def test_input_order_does_not_matter() -> None:
    slots = [recipe(D3, "c"), recipe(D1, "a"), recipe(D2, "b")]
    assert run(names("x", "y", "z"), slots) == run(
        names("x", "y", "z"), sorted(slots, key=lambda s: s.date)
    )


def test_locked_empty_slot_is_skipped_for_the_next_empty() -> None:
    result = run(names("x"), [empty(D1), empty(D2)], locked=[(D1, "dinner")])
    assert result == PlacementChoice(Placement.FILL, (D2, "dinner"))


def test_locked_cooked_slot_is_not_swapped_but_still_counts() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b")]
    result = run(names("y", "w"), slots, locked=[(D1, "dinner")])
    # a and b share y already (reuse 1); replacing only b with {y, w} keeps it: not higher
    assert result.kind is Placement.NONE
    result = run(names("x", "y", "z"), slots, locked=[(D1, "dinner")])
    assert result == PlacementChoice(Placement.SWAP, (D2, "dinner"))
    only = run(names("x"), [recipe(D1, "a")], locked=[(D1, "dinner")])
    assert only.kind is Placement.NONE


def test_suggestion_only_suits_breakfast() -> None:
    breakfast = frozenset({Meal.BREAKFAST})
    dinner_slots = [empty(D1, "dinner")]
    assert run(names("x"), dinner_slots, meals=breakfast).kind is Placement.NONE
    assert run(names("x"), [empty(D1, "breakfast")], meals=breakfast) == PlacementChoice(
        Placement.FILL, (D1, "breakfast")
    )


def test_swap_only_into_a_slot_whose_meal_fits() -> None:
    lunch = frozenset({Meal.LUNCH})
    slots = [recipe(D1, "a", "dinner"), recipe(D2, "b", "lunch")]
    result = run(names("x", "y", "z"), slots, meals=lunch)
    assert result == PlacementChoice(Placement.SWAP, (D2, "lunch"))


def test_empty_meals_never_places() -> None:
    result = run(names("x"), [empty(D1), recipe(D2, "a")], meals=frozenset())
    assert result.kind is Placement.NONE


def test_planner_insights_and_swap_scoring_agree_on_mixed_plan() -> None:
    labels = {
        "2 chicken breasts, diced": IngredientLabel("chicken breast", True),
        "chicken breast": IngredientLabel("chicken breast", True),
    }
    keys = {
        "e": {"2 chicken breasts, diced", "rice"},
        "f": {"chicken breast", "broccoli"},
        "g": {"lentils", "carrot"},  # unclassified
    }
    resolved = {rid: resolve(k, labels, frozenset()) for rid, k in keys.items()}
    assert resolved["e"] == {"chicken breast": 2, "rice": 1}
    assert resolved["g"] == {"lentils": 1, "carrot": 1}
    weights = name_weights(resolved.values())
    slots = [recipe(D1, "e"), recipe(D2, "f"), recipe(D3, "g")]
    result = plan_insights(slots, resolved, [])
    assert result.shared_counts == (("chicken breast", 2),)
    assert reuse_score([resolved["e"], resolved["f"], resolved["g"]], weights) == 2
    # a suggestion sharing the canonical name with E and F swaps in for G and raises reuse
    suggestion = resolve({"chicken breast", "lentils"}, labels, frozenset())
    choice = run(suggestion, slots, resolved=resolved)
    assert choice == PlacementChoice(Placement.SWAP, (D3, "dinner"))


def test_place_swaps_for_more_points_even_with_less_reuse() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b")]  # reuse 1 (y)
    result = run(names("m"), slots, points={"a": 2, "b": 0}, worth=2)
    assert result == PlacementChoice(Placement.SWAP, (D2, "dinner"))


def test_place_swaps_for_equal_points_and_more_reuse() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "c")]  # nothing shared
    result = run(names("x", "y"), slots, points={"a": 1, "c": 1}, worth=1)
    assert result == PlacementChoice(Placement.SWAP, (D2, "dinner"))


def test_place_never_swaps_for_fewer_points_even_with_more_reuse() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "c")]
    result = run(names("x", "y"), slots, points={"a": 2, "c": 2}, worth=1)
    assert result.kind is Placement.NONE


def test_place_does_not_swap_for_equal_points_and_equal_reuse() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b")]
    result = run(names("y", "w"), slots, points={"a": 1, "b": 1}, worth=1)
    assert result.kind is Placement.NONE


def test_place_gives_an_equal_pair_to_the_earlier_slot() -> None:
    slots = [recipe(D2, "b"), recipe(D1, "a")]
    result = run(names("m"), slots, points={"a": 0, "b": 0}, worth=2)
    assert result.slot == (D1, "dinner")


def test_place_fills_an_empty_slot_whatever_the_points() -> None:
    slots = [recipe(D1, "a"), empty(D2)]
    result = run(names("x"), slots, points={"a": 2}, worth=0)
    assert result == PlacementChoice(Placement.FILL, (D2, "dinner"))


def test_place_scores_reuse_with_the_counted_meals() -> None:
    fit = SuggestionFit(names("m", "n"), ALL)
    slots = [recipe(D1, "c")]

    without = place(fit, slots, RESOLVED, (), 0)
    with_counted = place(fit, slots, RESOLVED, (), 0, counted=[names("m", "n")])

    assert without.kind is Placement.NONE
    assert with_counted == PlacementChoice(Placement.SWAP, (D1, "dinner"))


def test_fill_fits_only_an_empty_slot() -> None:
    assert placement_fits(Placement.FILL, SlotKind.EMPTY)
    assert not placement_fits(Placement.FILL, SlotKind.RECIPE)
    assert not placement_fits(Placement.FILL, SlotKind.LEFTOVER)


def test_swap_fits_only_a_cooked_slot() -> None:
    assert placement_fits(Placement.SWAP, SlotKind.RECIPE)
    assert not placement_fits(Placement.SWAP, SlotKind.EMPTY)
    assert not placement_fits(Placement.SWAP, SlotKind.LEFTOVER)


def test_none_or_a_missing_slot_never_fits() -> None:
    for kind in (*SlotKind, None):
        assert not placement_fits(Placement.NONE, kind)
    assert not placement_fits(Placement.FILL, None)
    assert not placement_fits(Placement.SWAP, None)


def test_shared_keeps_the_raw_key_whose_canonical_name_is_in_the_plan() -> None:
    labels = {"chicken breasts, diced": IngredientLabel("chicken breast", True)}

    shared = shared_ingredients(
        ("chicken breasts, diced", "lentils"), labels, frozenset(), {"chicken breast"}
    )

    assert shared == {"chicken breasts, diced"}


def test_shared_matches_an_unlabelled_key_by_its_own_text() -> None:
    assert shared_ingredients(("rice", "lentils"), {}, frozenset(), {"rice"}) == {"rice"}


def test_shared_never_includes_a_staple_key() -> None:
    labels = {"chicken stock": IngredientLabel("chicken", False)}
    staples = frozenset({"chicken stock"})

    assert shared_ingredients(("chicken stock",), labels, staples, {"chicken"}) == frozenset()


def test_shared_never_includes_a_key_whose_canonical_name_is_a_staple() -> None:
    labels = {"sea salt flakes": IngredientLabel("salt", False)}
    staples = frozenset({"salt"})

    assert shared_ingredients(("sea salt flakes",), labels, staples, {"salt"}) == frozenset()


def test_shared_is_empty_without_keys_or_plan_names() -> None:
    assert shared_ingredients((), {}, frozenset(), {"rice"}) == frozenset()
    assert shared_ingredients(("rice",), {}, frozenset(), frozenset()) == frozenset()
