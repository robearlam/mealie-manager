from datetime import date, timedelta

import pytest

from mealie_manager.domain.models import Recipe
from mealie_manager.domain.variety import swap_allowed, swap_options

DAY = date(2026, 12, 10)


def _recipe(name: str) -> Recipe:
    return Recipe(name.lower(), name.lower(), name, None, None, frozenset())


def test_no_cooks_is_allowed() -> None:
    assert swap_allowed([], DAY, 0)


@pytest.mark.parametrize("n", [1, 7, 365])
def test_earlier_cook_exactly_n_days_back_is_allowed_and_one_less_is_not(n: int) -> None:
    assert swap_allowed([DAY - timedelta(days=n)], DAY, n)
    assert not swap_allowed([DAY - timedelta(days=n - 1)], DAY, n)


@pytest.mark.parametrize("n", [1, 7, 365])
def test_later_cook_exactly_n_days_ahead_is_allowed_and_one_less_is_not(n: int) -> None:
    assert swap_allowed([DAY + timedelta(days=n)], DAY, n)
    assert not swap_allowed([DAY + timedelta(days=n - 1)], DAY, n)


def test_same_day_cook_is_blocked() -> None:
    assert not swap_allowed([DAY], DAY, 3)


def test_zero_window_blocks_any_cook() -> None:
    assert not swap_allowed([DAY - timedelta(days=100)], DAY, 0)
    assert not swap_allowed([DAY + timedelta(days=100)], DAY, 0)


def test_one_blocking_cook_among_many_blocks() -> None:
    cooks = [DAY - timedelta(days=30), DAY + timedelta(days=2)]
    assert not swap_allowed(cooks, DAY, 5)


def test_options_exclude_current_order_by_name_and_mix_history_and_plan() -> None:
    recipes = [
        _recipe("Zucchini"),
        _recipe("Apple"),
        _recipe("Mango"),
        _recipe("Beans"),
        _recipe("Pie"),
    ]
    history = {"mango": DAY - timedelta(days=2)}
    plan_cooks = {"beans": [DAY + timedelta(days=1)], "pie": [DAY + timedelta(days=10)]}
    found = swap_options(recipes, DAY, 5, history, plan_cooks, "apple")
    assert [recipe.name for recipe in found] == ["Pie", "Zucchini"]


def test_options_with_no_current_recipe() -> None:
    found = swap_options([_recipe("B"), _recipe("A")], DAY, 0, {}, {}, None)
    assert [recipe.name for recipe in found] == ["A", "B"]


def test_ranked_options_go_by_points_then_reuse_then_name() -> None:
    recipes = [_recipe(name) for name in ("Ant", "Bee", "Cat", "Dog", "Eel")]
    rank = {"ant": (1, 0), "bee": (2, 0), "cat": (1, 3), "dog": (2, 1)}
    found = swap_options(recipes, DAY, 0, {}, {}, None, rank=rank)
    assert [recipe.name for recipe in found] == ["Dog", "Bee", "Cat", "Ant", "Eel"]


def test_options_with_zero_window_drop_recipes_cooked_in_the_plan() -> None:
    found = swap_options(
        [_recipe("A"), _recipe("B")], DAY, 0, {}, {"a": [DAY + timedelta(days=3)]}, None
    )
    assert [recipe.name for recipe in found] == ["B"]
