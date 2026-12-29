import ast
import datetime as dt
from pathlib import Path

import pytest

from mealie_manager.domain import insights
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.insights import (
    LevelChip,
    PreferenceFigure,
    format_saving,
    level_chips,
    plan_insights,
    preference_figures,
    suggestion_saving,
)
from mealie_manager.domain.levels import (
    Level,
    LevelSource,
    MeasureLevel,
    Preference,
    RecipeLevels,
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


def test_counted_meals_raise_counts_but_never_what_to_buy() -> None:
    slots = [_recipe_slot(0, "A")]

    result = plan_insights(slots, KEYS, [], ["D", "D"])

    assert result.to_buy == 4
    assert result.shared_counts == (("peppers", 3), ("rice", 3), ("soy sauce", 3))


def test_counted_meals_alone_share_nothing_and_staples_and_unknown_ids_add_nothing() -> None:
    keys = {**KEYS, "C": {"kale", "salt"}, "S": {"salt", "chicken"}}
    slots = [_recipe_slot(0, "A"), _recipe_slot(1, "missing")]

    result = plan_insights(slots, keys, ["salt", "chicken"], ["C", "C", "S", "gone"])

    assert result.shared_counts == ()
    assert result.to_buy == 3


def test_saving_ignores_counted_recipes_in_the_library() -> None:
    keys = {**KEYS, "counted": {"noodles"}}
    slots = [_recipe_slot(0, "A"), _plain(SlotKind.EMPTY, 1)]
    target = (DAY + dt.timedelta(days=1), "dinner")

    assert suggestion_saving(slots, keys, [], ["noodles"], Placement.FILL, target) == 1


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


@pytest.mark.parametrize("source", list(LevelSource))
@pytest.mark.parametrize("level", list(Level))
@pytest.mark.parametrize(
    ("preference", "measure"),
    [
        (Preference.LOWER_CALORIE, "calorie"),
        (Preference.HIGHER_PROTEIN, "protein"),
        (Preference.LOWER_COST, "cost"),
    ],
)
def test_level_chip_words(
    preference: Preference, measure: str, level: Level, source: LevelSource
) -> None:
    levels = RecipeLevels(**{measure: MeasureLevel(level, source)})
    suffix = " (est.)" if source is LevelSource.AI else ""

    assert level_chips(levels, [preference]) == (
        LevelChip(measure, f"{level.value.capitalize()} {measure}{suffix}"),
    )


def _levels(
    calorie: Level | None = None, protein: Level | None = None, cost: Level | None = None
) -> RecipeLevels:
    def measure(level: Level | None) -> MeasureLevel | None:
        return None if level is None else MeasureLevel(level, LevelSource.MEALIE)

    return RecipeLevels(measure(calorie), measure(protein), measure(cost))


def test_level_chips_show_only_known_and_chosen_measures_in_fixed_order() -> None:
    every = _levels(Level.LOW, Level.HIGH, Level.MEDIUM)
    backwards = list(reversed(Preference))

    assert [c.measure for c in level_chips(every, backwards)] == ["calorie", "protein", "cost"]
    assert [c.measure for c in level_chips(every, [Preference.HIGHER_PROTEIN])] == ["protein"]
    assert level_chips(RecipeLevels(), backwards) == ()
    assert level_chips(every, []) == ()


def test_preference_figures_count_cooked_meals_at_the_wanted_level() -> None:
    estimated = MeasureLevel(Level.LOW, LevelSource.AI)
    levels = {
        "low": _levels(Level.LOW, Level.HIGH, Level.LOW),
        "medium": _levels(Level.MEDIUM, Level.MEDIUM, Level.MEDIUM),
        "unwanted": _levels(Level.HIGH, Level.LOW, Level.HIGH),
        "estimate": RecipeLevels(calorie=estimated),
        "unknown": RecipeLevels(),
    }
    ids = ["low", "low", "medium", "unwanted", "estimate", "unknown", "gone"]
    slots = [_recipe_slot(offset, recipe_id) for offset, recipe_id in enumerate(ids)]
    slots += [_plain(SlotKind.LEFTOVER, 7), _plain(SlotKind.EMPTY, 8)]

    assert preference_figures(slots, levels, list(reversed(Preference))) == (
        PreferenceFigure(Preference.LOWER_CALORIE, 3, 7, "low calorie"),
        PreferenceFigure(Preference.HIGHER_PROTEIN, 2, 7, "high protein"),
        PreferenceFigure(Preference.LOWER_COST, 2, 7, "low cost"),
    )


@pytest.mark.parametrize(
    "slots",
    [[], [_plain(SlotKind.EMPTY, 0), _plain(SlotKind.LEFTOVER, 1)]],
    ids=["no-slots", "none-cooked"],
)
def test_preference_figures_with_no_cooked_meal(slots: list[SlotState]) -> None:
    assert preference_figures(slots, {}, [Preference.LOWER_CALORIE]) == (
        PreferenceFigure(Preference.LOWER_CALORIE, 0, 0, "low calorie"),
    )
    assert preference_figures(slots, {}, []) == ()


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
