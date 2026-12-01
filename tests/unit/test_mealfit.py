import pytest

from mealie_manager.domain.mealfit import effective_meal_fit, meal_fit, meal_fits, tag_meal_fit
from mealie_manager.domain.models import Meal, Recipe

ALL = frozenset(Meal)


def test_no_tags_and_no_ai_fits_every_meal() -> None:
    assert meal_fit([], None) == ALL
    assert meal_fit(frozenset(), None) == ALL


def test_no_tags_uses_the_ai_set() -> None:
    assert meal_fit([], frozenset({Meal.LUNCH})) == frozenset({Meal.LUNCH})


def test_empty_ai_set_is_not_a_meal() -> None:
    assert meal_fit([], frozenset()) == frozenset()


def test_meal_tag_beats_the_ai_label() -> None:
    assert meal_fit(["breakfast"], frozenset({Meal.DINNER})) == frozenset({Meal.BREAKFAST})


def test_several_meal_tags_give_the_union() -> None:
    assert meal_fit(["lunch", "Dinner"], None) == frozenset({Meal.LUNCH, Meal.DINNER})


def test_not_a_meal_wins_over_a_meal_tag_and_the_ai() -> None:
    assert meal_fit(["not a meal", "breakfast"], ALL) == frozenset()


@pytest.mark.parametrize("tag", ["Not a meal", "NOT A MEAL", "  not a meal ", "Not  a   meal"])
def test_not_a_meal_matches_case_and_spacing(tag: str) -> None:
    assert tag_meal_fit([tag]) == frozenset()


def test_unrelated_tags_count_as_no_tag() -> None:
    assert tag_meal_fit(["vegan", "quick"]) is None
    assert meal_fit(["vegan"], frozenset({Meal.LUNCH})) == frozenset({Meal.LUNCH})
    assert meal_fit(["vegan"], None) == ALL


def test_tag_meal_fit_of_nothing_is_none() -> None:
    assert tag_meal_fit([]) is None


def test_effective_fit_precedence() -> None:
    tag = frozenset({Meal.LUNCH})
    assert effective_meal_fit(tag, frozenset({Meal.DINNER})) == tag
    assert effective_meal_fit(frozenset(), frozenset({Meal.DINNER})) == frozenset()
    assert effective_meal_fit(None, frozenset({Meal.DINNER})) == frozenset({Meal.DINNER})
    assert effective_meal_fit(None, None) == ALL


def test_meal_fits_covers_every_recipe() -> None:
    tagged = Recipe("a", "a", "A", None, None, frozenset(), frozenset({"breakfast"}))
    plain = Recipe("b", "b", "B", None, None, frozenset())
    unfit = Recipe("c", "c", "C", None, None, frozenset())
    result = meal_fits([tagged, plain, unfit], {"b": frozenset({Meal.DINNER}), "c": frozenset()})
    assert result == {
        "a": frozenset({Meal.BREAKFAST}),
        "b": frozenset({Meal.DINNER}),
        "c": frozenset(),
    }
