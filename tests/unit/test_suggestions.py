import ast
from datetime import date, timedelta
from pathlib import Path

from mealie_manager.domain import suggestions
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.models import Placement, SlotKind
from mealie_manager.domain.suggestions import PlacementChoice, place, placement_fits

D1, D2, D3, D4 = (date(2026, 12, 1) + timedelta(days=i) for i in range(4))
STAPLES = ["salt"]


def recipe(day: date, rid: str, meal: str = "dinner") -> SlotState:
    return SlotState(day, meal, SlotKind.RECIPE, recipe_id=rid, recipe_name=rid)


def empty(day: date, meal: str = "dinner") -> SlotState:
    return SlotState(day, meal, SlotKind.EMPTY)


def leftover(day: date, source: date, rid: str, meal: str = "lunch") -> SlotState:
    return SlotState(day, meal, SlotKind.LEFTOVER, recipe_id=rid, source=(source, "dinner"))


KEYS = {"a": {"x", "y"}, "b": {"y", "z"}, "c": {"p", "q", "r"}}


def run(
    sugg: set[str],
    slots: list[SlotState],
    cooks: tuple[date, ...] = (),
    n: int = 0,
    staples: list[str] = STAPLES,
    keys: dict[str, set[str]] = KEYS,
) -> PlacementChoice:
    return place(sugg, slots, keys, staples, cooks, n)


def test_module_imports_only_stdlib_and_domain() -> None:
    tree = ast.parse(Path(suggestions.__file__).read_text())
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.append(node.module)
    allowed_std = {"collections.abc", "dataclasses", "datetime"}
    for name in names:
        if name.startswith("mealie_manager"):
            assert name.startswith("mealie_manager.domain")
        else:
            assert name in allowed_std


def test_one_empty_slot_is_filled() -> None:
    assert run({"x"}, [empty(D1)]) == PlacementChoice(Placement.FILL, (D1, "dinner"))


def test_empty_slot_beats_a_better_swap() -> None:
    slots = [recipe(D1, "c"), empty(D2)]
    assert run({"p"}, slots).kind is Placement.FILL


def test_earlier_of_two_empties_is_filled() -> None:
    assert run({"x"}, [empty(D2), empty(D1)]).slot == (D1, "dinner")


def test_blocked_earlier_empty_falls_to_later() -> None:
    # cook on D1 with n=3: D1 and D3 blocked? D3-D1=2 <3 blocked; D4 allowed.
    result = run({"x"}, [empty(D1), empty(D4)], cooks=(D1,), n=3)
    assert result == PlacementChoice(Placement.FILL, (D4, "dinner"))


def test_swap_when_all_empties_blocked_and_count_lower() -> None:
    slots = [empty(D1), recipe(D4, "c"), recipe(D3, "a")]
    result = run({"x"}, slots, cooks=(D1 - timedelta(days=1),), n=3)
    # D1 blocked (1 day away); D3 blocked (3 days away is allowed), so swap allowed there
    assert result.kind is Placement.SWAP
    assert result.slot == (D4, "dinner")


def test_equal_count_is_none() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b")]  # x,y,z = 3
    assert run({"x", "y", "z"}, slots).kind is Placement.NONE


def test_every_swap_higher_is_none() -> None:
    slots = [recipe(D1, "a")]
    assert run({"m", "n", "o"}, slots) == PlacementChoice(Placement.NONE, None)


def test_tie_between_lower_swaps_takes_earlier() -> None:
    keys = {"a": {"u1"}, "b": {"u2"}, "c": {"x", "y"}}
    # current 4; replacing any one slot with {x} gives 3
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    assert run({"x"}, slots, keys=keys).slot == (D1, "dinner")


def test_later_slot_with_lower_count_wins() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    # current {x,y,z,p,q,r}=6; replacing c with {x}: {x,y,z}=3; others give 5
    assert run({"x"}, slots).slot == (D3, "dinner")


def test_blocked_best_swap_falls_to_next_best() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    # best swap is D3 ({x,y,z}=3) but a cook on D3 blocks D2 and D3; D1 gives 5 < 6
    result = run({"y"}, slots, cooks=(D3,), n=2)
    assert result.slot == (D1, "dinner")


def test_only_leftovers_and_blocked_empty_is_none() -> None:
    slots = [leftover(D2, D1, "a"), empty(D3)]
    assert run({"x"}, slots, cooks=(D3,), n=2) == PlacementChoice(Placement.NONE, None)


def test_leftover_between_recipes_adds_no_keys_and_is_not_a_target() -> None:
    slots = [recipe(D1, "a"), leftover(D1, D1, "a"), recipe(D2, "c")]
    result = run({"x"}, slots)
    assert result.slot in {(D1, "dinner"), (D2, "dinner")}
    assert result.slot != (D1, "lunch")
    assert result.slot == (D2, "dinner")  # current {x,y,p,q,r}=5 -> {x,y}=2


def test_no_slots_is_none() -> None:
    assert run({"x"}, []).kind is Placement.NONE


def test_only_leftover_slots_is_none() -> None:
    assert run({"x"}, [leftover(D2, D1, "a")]).kind is Placement.NONE


def test_staple_only_suggestion_never_raises_count() -> None:
    keys = {"a": {"x", "salt"}, "b": {"y"}}
    slots = [recipe(D1, "a"), recipe(D2, "b")]
    # current {x,y}=2; replacing a with only a staple -> {y}=1
    assert run({"salt"}, slots, keys=keys).slot == (D1, "dinner")
    # a single recipe holding only staples: current 0, nothing lower
    assert run({"salt"}, [recipe(D1, "a")], keys={"a": {"salt"}}).kind is Placement.NONE


def test_staples_in_recipe_keys_are_ignored() -> None:
    keys = {"a": {"x", "salt"}}
    # current is 1 (x); replacing with {"x"} is 1, not lower
    assert run({"x", "salt"}, [recipe(D1, "a")], keys=keys).kind is Placement.NONE


def test_zero_days_without_cooks_is_allowed() -> None:
    assert run({"x"}, [empty(D1)], n=0).kind is Placement.FILL
    assert run({"x"}, [recipe(D1, "c")], n=0).kind is Placement.SWAP


def test_zero_days_with_a_cook_is_blocked() -> None:
    assert run({"x"}, [empty(D1), recipe(D2, "c")], cooks=(D4,), n=0).kind is Placement.NONE


def test_cooks_block_before_and_after() -> None:
    slots = [empty(D2)]
    assert run({"x"}, slots, cooks=(D1,), n=3).kind is Placement.NONE
    assert run({"x"}, slots, cooks=(D3,), n=3).kind is Placement.NONE
    assert run({"x"}, slots, cooks=(D4 + timedelta(days=5),), n=3).kind is Placement.FILL


def test_input_order_does_not_matter() -> None:
    slots = [recipe(D3, "c"), recipe(D1, "a"), recipe(D2, "b")]
    assert run({"x"}, slots) == run({"x"}, sorted(slots, key=lambda s: s.date))


def test_raw_and_normalised_staples_match() -> None:
    keys = {"a": {"x", "salt"}, "b": {"y"}}
    slots = [recipe(D1, "a"), recipe(D2, "b")]
    raw = run({"salt"}, slots, keys=keys, staples=[" Salt "])
    assert raw == run({"salt"}, slots, keys=keys, staples=["salt"])
    assert raw.slot == (D1, "dinner")


def test_locked_empty_slot_is_skipped_for_the_next_empty() -> None:
    slots = [empty(D1), empty(D2)]
    result = place({"x"}, slots, KEYS, STAPLES, (), 0, locked=[(D1, "dinner")])
    assert result == PlacementChoice(Placement.FILL, (D2, "dinner"))


def test_locked_cooked_slot_is_not_swapped() -> None:
    slots = [recipe(D1, "a"), recipe(D2, "b"), recipe(D3, "c")]
    result = place({"x"}, slots, KEYS, STAPLES, (), 0, locked=[(D3, "dinner")])
    assert result.kind is Placement.SWAP
    assert result.slot != (D3, "dinner")


def test_locked_slots_still_count_in_the_union() -> None:
    # Slot a is locked; swapping b ({y,z}) for {y} gives {x,y} = 2 < 3.
    slots = [recipe(D1, "a"), recipe(D2, "b")]
    result = place({"y"}, slots, KEYS, STAPLES, (), 0, locked=[(D1, "dinner")])
    assert result == PlacementChoice(Placement.SWAP, (D2, "dinner"))
    # The only cooked slot is locked: nothing can be swapped.
    only = place({"x"}, [recipe(D1, "a")], KEYS, STAPLES, (), 0, locked=[(D1, "dinner")])
    assert only.kind is Placement.NONE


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
