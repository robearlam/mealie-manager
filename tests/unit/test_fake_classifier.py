"""The fake classifier runs its scripted replies through the real parsers."""

import pytest

from mealie_manager.clients.llm.base import (
    LlmError,
    LlmModelNotFoundError,
    LlmModelRejectedError,
    LlmTruncatedError,
    LlmUnavailableError,
)
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.levels import RecipeLevels, ai_levels
from mealie_manager.domain.models import MEAL_ORDER, Meal, RecipeLabels, RecipeToClassify
from tests.fakes.fake_llm import FakeClassifier, FakeUrlFinder


def _fake() -> FakeClassifier:
    return FakeClassifier(model="m1", provider="anthropic")


def test_unscripted_recipes_fit_every_meal_and_unscripted_keys_map_to_themselves() -> None:
    fake = _fake()
    assert fake.classify_recipes([RecipeToClassify("a", "Soup", ())]) == {
        "a": RecipeLabels(frozenset(MEAL_ORDER))
    }
    assert fake.classify_ingredients(["leek"]) == {"leek": IngredientLabel("leek", False)}


def test_scripted_meals_and_labels() -> None:
    fake = _fake()
    fake.meal_fit("Brownies")
    fake.meal_fit("Pancakes", "breakfast")
    fake.label("onion", "onion", True)
    found = fake.classify_recipes(
        [RecipeToClassify("a", "Brownies", ()), RecipeToClassify("b", "Pancakes", ())]
    )
    assert found == {
        "a": RecipeLabels(frozenset()),
        "b": RecipeLabels(frozenset({Meal.BREAKFAST})),
    }
    assert fake.classify_ingredients(["red onion"]) == {"red onion": IngredientLabel("onion", True)}


def test_scripted_levels_come_back_and_unscripted_ones_are_not_known() -> None:
    fake = _fake()
    fake.levels("Soup", calorie="low", cost="high")
    found = fake.classify_recipes(
        [RecipeToClassify("a", "Soup", ()), RecipeToClassify("b", "Stew", ())]
    )
    assert found["a"].levels == ai_levels("low", None, "high")
    assert found["a"].levels.protein is None
    assert found["b"].levels == RecipeLevels()


def test_requests_are_logged_with_names_keys_and_model() -> None:
    fake = _fake()
    fake.classify_recipes([RecipeToClassify("a", "Soup", ("leek",))])
    fake.classify_ingredients(["leek"])
    assert [(r.kind, r.items, r.provider, r.model) for r in fake.requests] == [
        ("recipes", ("Soup",), "anthropic", "m1"),
        ("ingredients", ("leek",), "anthropic", "m1"),
    ]


def test_fail_logs_the_attempt_and_raises() -> None:
    fake = _fake()
    fake.fail = True
    with pytest.raises(LlmUnavailableError) as info:
        fake.classify_ingredients(["leek"])
    assert str(info.value) == "Anthropic is unavailable"
    assert len(fake.requests) == 1


def test_fail_ingredients_leaves_recipes_working() -> None:
    fake = _fake()
    fake.fail_ingredients = True
    assert fake.classify_recipes([RecipeToClassify("a", "Soup", ())])
    with pytest.raises(LlmUnavailableError):
        fake.classify_ingredients(["leek"])
    assert [r.kind for r in fake.requests] == ["recipes", "ingredients"]


def test_cut_off_above_logs_then_raises_for_larger_ingredient_requests_only() -> None:
    fake = _fake()
    fake.cut_off_above = 1
    recipes = [RecipeToClassify("a", "Soup", ()), RecipeToClassify("b", "Stew", ())]
    assert len(fake.classify_recipes(recipes)) == 2
    assert fake.classify_ingredients(["leek"])
    with pytest.raises(LlmTruncatedError):
        fake.classify_ingredients(["leek", "rice"])
    assert fake.requests[-1].items == ("leek", "rice")


@pytest.mark.parametrize(
    ("switch", "error"),
    [("missing_models", LlmModelNotFoundError), ("rejected_models", LlmModelRejectedError)],
)
def test_the_finders_model_switches_apply_to_both_methods(
    switch: str, error: type[LlmError]
) -> None:
    finder = FakeUrlFinder()
    getattr(finder, switch).add("m1")
    fake = FakeClassifier(finder=finder, model="m1")
    with pytest.raises(error):
        fake.classify_recipes([RecipeToClassify("a", "Soup", ())])
    with pytest.raises(error):
        fake.classify_ingredients(["leek"])
    assert len(fake.requests) == 2
    fake.model = "m2"
    assert fake.classify_ingredients(["leek"]) == {"leek": IngredientLabel("leek", False)}


def test_empty_input_makes_no_request() -> None:
    fake = _fake()
    assert fake.classify_recipes([]) == {}
    assert fake.classify_ingredients([]) == {}
    assert fake.requests == []


def test_hostile_mode_never_returns_the_text() -> None:
    fake = _fake()
    fake.hostile = True
    recipes = fake.classify_recipes([RecipeToClassify("a", "Soup", ())])
    labels = fake.classify_ingredients(["leek"])
    assert fake.hostile_text not in repr(recipes) + repr(labels)
    assert set(recipes) == {"a"}
    assert set(labels) == {"leek"}


def test_dish_names_default_to_the_normalised_title_and_can_be_scripted() -> None:
    fake = _fake()
    fake.dish_name("Easy Fried Rice", "fried rice")
    found = fake.classify_dish_names([("a", "Easy Fried Rice"), ("b", "  Beef   Stew "), ("c", "")])
    assert found == {"a": "fried rice", "b": "beef stew"}
    assert [(r.kind, r.items) for r in fake.requests] == [
        ("dishes", ("Easy Fried Rice", "  Beef   Stew ", ""))
    ]


def test_fail_dishes_leaves_the_other_kinds_working() -> None:
    fake = _fake()
    fake.fail_dishes = True
    assert fake.classify_ingredients(["leek"])
    with pytest.raises(LlmUnavailableError):
        fake.classify_dish_names([("a", "Soup")])
    assert [r.kind for r in fake.requests] == ["ingredients", "dishes"]


def test_dishes_cut_off_above_applies_to_dish_requests_only() -> None:
    fake = _fake()
    fake.dishes_cut_off_above = 1
    fake.cut_off_above = None
    assert fake.classify_ingredients(["leek", "rice"])
    assert fake.classify_dish_names([("a", "Soup")])
    with pytest.raises(LlmTruncatedError):
        fake.classify_dish_names([("a", "Soup"), ("b", "Stew")])


def test_dish_requests_need_a_model_and_empty_input_makes_none() -> None:
    fake = FakeClassifier(provider="anthropic")
    assert fake.classify_dish_names([]) == {}
    with pytest.raises(LlmUnavailableError):
        fake.classify_dish_names([("a", "Soup")])
    assert fake.requests == []


def test_hostile_mode_never_returns_dish_text() -> None:
    fake = _fake()
    fake.hostile = True
    found = fake.classify_dish_names([("a", "Soup")])
    assert found == {"a": "soup"}
    assert fake.hostile_text not in repr(found)
