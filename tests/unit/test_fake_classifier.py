"""The fake classifier runs its scripted replies through the real parsers."""

import pytest

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.models import MEAL_ORDER, Meal, RecipeToClassify
from tests.fakes.fake_llm import FakeClassifier


def _fake() -> FakeClassifier:
    return FakeClassifier(model="m1", provider="anthropic")


def test_unscripted_recipes_fit_every_meal_and_unscripted_keys_map_to_themselves() -> None:
    fake = _fake()
    assert fake.classify_recipes([RecipeToClassify("a", "Soup", ())]) == {
        "a": frozenset(MEAL_ORDER)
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
    assert found == {"a": frozenset(), "b": frozenset({Meal.BREAKFAST})}
    assert fake.classify_ingredients(["red onion"]) == {"red onion": IngredientLabel("onion", True)}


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
