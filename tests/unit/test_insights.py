import ast
import datetime as dt
from pathlib import Path

from mealie_manager.domain import insights
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.insights import (
    format_saving,
    plan_insights,
    suggestion_saving,
)
from mealie_manager.domain.models import LeftoverMode, Meal, Placement, Recipe, SlotKind
from mealie_manager.domain.planner import plan_meals
from mealie_manager.domain.slots import build_slots

DAY = dt.date(2026, 12, 1)
KEYS = {
    "A": {"chicken", "peppers", "rice", "soy sauce"},
    "D": {"rice", "peppers", "egg", "soy sauce"},
}
MINUS = chr(0x2212)


def _recipe_slot(offset: int, recipe_id: str) -> SlotState:
    return SlotState(DAY + dt.timedelta(days=offset), "dinner", SlotKind.RECIPE, recipe_id)


def _plain(kind: SlotKind, offset: int) -> SlotState:
    return SlotState(DAY + dt.timedelta(days=offset), "dinner", kind)


def test_prd_example_counts() -> None:
    result = plan_insights([_recipe_slot(0, "A"), _recipe_slot(1, "D")], KEYS, [])

    assert result.to_buy == 5
    assert result.shared == {"peppers", "rice", "soy sauce"}
    assert result.shared_counts == (("peppers", 2), ("rice", 2), ("soy sauce", 2))
    assert result.count_for("rice") == 2
    assert result.count_for("egg") == 0
    assert result.leftovers == 0


def test_staples_change_no_figure() -> None:
    keys = {name: {*value, "salt", "olive oil"} for name, value in KEYS.items()}

    slots = [_recipe_slot(0, "A"), _recipe_slot(1, "D")]

    result = plan_insights(slots, keys, ["Salt", "olive oil"])

    assert result.to_buy == 5
    assert "salt" not in result.shared
    assert "olive oil" not in result.shared


def test_same_recipe_twice_counts_keys_twice_but_buys_once() -> None:
    result = plan_insights([_recipe_slot(0, "A"), _recipe_slot(1, "A")], KEYS, [])

    assert result.to_buy == 4
    assert result.shared == KEYS["A"]
    assert result.count_for("chicken") == 2


def test_leftover_and_empty_slots_add_nothing() -> None:
    slots = [_recipe_slot(0, "A"), _plain(SlotKind.LEFTOVER, 1), _plain(SlotKind.EMPTY, 2)]

    result = plan_insights(slots, KEYS, [])

    assert (result.to_buy, result.shared, result.leftovers) == (4, frozenset(), 1)


def test_empty_plan_and_only_empty_slots() -> None:
    zero: tuple[int, frozenset[str], int] = (0, frozenset(), 0)
    for slots in ([], [_plain(SlotKind.EMPTY, 0)]):
        result = plan_insights(slots, KEYS, [])
        assert (result.to_buy, result.shared, result.leftovers) == zero


def test_unknown_recipe_id_has_no_keys() -> None:
    result = plan_insights([_recipe_slot(0, "missing")], KEYS, [])

    assert result.to_buy == 0


def test_fill_adds_only_new_keys() -> None:
    slots = [_recipe_slot(0, "A"), _plain(SlotKind.EMPTY, 1)]
    target = (DAY + dt.timedelta(days=1), "dinner")

    delta = suggestion_saving(
        slots, KEYS, ["salt"], ["rice", "noodles", "salt"], Placement.FILL, target
    )

    assert delta == 1


def test_swap_can_save_ingredients() -> None:
    slots = [_recipe_slot(0, "A"), _recipe_slot(1, "D")]
    target = (DAY + dt.timedelta(days=1), "dinner")

    delta = suggestion_saving(slots, KEYS, [], ["chicken", "rice"], Placement.SWAP, target)

    assert delta == -1


def test_swap_with_full_overlap_is_not_positive() -> None:
    slots = [_recipe_slot(0, "A"), _recipe_slot(1, "D")]
    target = (DAY + dt.timedelta(days=1), "dinner")

    delta = suggestion_saving(slots, KEYS, [], ["egg", "rice", "peppers"], Placement.SWAP, target)

    assert delta == 0


def test_no_placement_is_zero() -> None:
    slots = [_recipe_slot(0, "A")]

    assert suggestion_saving(slots, KEYS, [], ["x"], Placement.NONE, None) == 0
    assert suggestion_saving(slots, KEYS, [], ["x"], Placement.FILL, None) == 0


def test_format_saving() -> None:
    assert format_saving(1) == "+1 ingredient to buy"
    assert format_saving(3) == "+3 ingredients to buy"
    assert format_saving(-1) == f"{MINUS}1 ingredient to buy"
    assert format_saving(-2) == f"{MINUS}2 ingredients to buy"
    assert format_saving(0) == "no change to the shopping list"


def test_module_imports_only_the_domain_and_stdlib() -> None:
    tree = ast.parse(Path(insights.__file__).read_text())
    modules = [
        name
        for node in ast.walk(tree)
        for name in (
            [alias.name for alias in node.names]
            if isinstance(node, ast.Import)
            else [node.module or ""]
            if isinstance(node, ast.ImportFrom)
            else []
        )
    ]
    banned = ("services", "web", "clients", "db")

    assert not [m for m in modules if any(f".{b}" in m for b in banned)]


def test_to_buy_counts_the_distinct_ingredients_of_the_planned_recipes() -> None:
    recipes = [
        Recipe(name, name, name, 2, None, frozenset(keys))
        for name, keys in {**KEYS, "X": {"kale", "rice"}, "Y": {"kale", "egg", "salt"}}.items()
    ]
    slots = build_slots(DAY, 3, [Meal.DINNER])

    outcome = plan_meals(recipes, slots, ["salt"], 7, people=2, leftovers=LeftoverMode.NONE)
    states = [
        SlotState(
            p.slot.date,
            p.slot.meal.value,
            p.kind,
            p.recipe.id if p.recipe else None,
            p.recipe.name if p.recipe else None,
        )
        for p in outcome.slots
    ]
    keys = {r.id: r.ingredient_keys for r in recipes}

    cooked = [keys[p.recipe.id] for p in outcome.slots if p.recipe and p.kind is SlotKind.RECIPE]
    distinct = frozenset().union(*cooked) - {"salt"}

    assert plan_insights(states, keys, ["salt"]).to_buy == len(distinct)
