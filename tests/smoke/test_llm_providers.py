"""Live provider smoke tests: real, billed API calls, run by hand.

Run them with the provider keys in the environment::

    ANTHROPIC_API_KEY=... OPENAI_API_KEY=... GEMINI_API_KEY=... uv run pytest tests/smoke -m smoke

A provider's tests skip when its env var (``ANTHROPIC_API_KEY``, ``OPENAI_API_KEY`` or
``GEMINI_API_KEY``) is unset. Every test makes real, billed calls; ``factory/validate`` deselects
them (``-m 'not smoke'``).

Each test lists the key's models and uses only the model the app would recommend (ADR-014); a
provider with no chat model or no recommended model fails. ``test_the_key_lists_chat_models``
checks that much, and the other tests check that the recommended model completes a classification
request and a web-search request. Report a failure for a decision; do not add a model name to the
code.
"""

import os

import pytest

from mealie_manager.clients.llm.registry import create_classifier, create_finder
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.modelchoice import choices
from mealie_manager.domain.models import Meal, RecipeToClassify

pytestmark = pytest.mark.smoke

PROVIDERS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def _key(provider: str) -> str:
    env_var = PROVIDERS[provider]
    key = os.environ.get(env_var, "").strip()
    if not key:
        pytest.skip(f"{env_var} not set")
    return key


def _recommended_model(provider: str, key: str) -> str:
    found = choices(provider, create_finder(provider, key).list_models())
    assert found is not None, f"{provider}: the key lists no chat models"
    ids = ", ".join(model.id for model in found.models)
    assert found.recommended is not None, f"{provider}: no recommended model among {ids}"
    return found.recommended


@pytest.mark.parametrize("provider", PROVIDERS)
def test_the_key_lists_chat_models(provider: str) -> None:
    key = _key(provider)
    _recommended_model(provider, key)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_classification_returns_strict_labels(provider: str) -> None:
    key = _key(provider)
    model = _recommended_model(provider, key)
    label = f"{provider} model {model}"
    classifier = create_classifier(provider, key, model)

    recipe = RecipeToClassify("smoke-1", "Chicken and rice bake", ("chicken", "rice"))
    fit = classifier.classify_recipes([recipe])
    assert set(fit) == {"smoke-1"}, label
    found = fit["smoke-1"]
    assert isinstance(found.meals, frozenset), label
    assert all(isinstance(meal, Meal) for meal in found.meals), label
    assert found.levels.calorie is not None, label
    assert found.levels.protein is not None, label
    assert found.levels.cost is not None, label

    sent = ["chicken", "rice"]
    labels = classifier.classify_ingredients(sent)
    assert set(labels) <= set(sent), label
    for ingredient in labels.values():
        assert isinstance(ingredient, IngredientLabel), label
        assert isinstance(ingredient.canonical_name, str), label
        assert ingredient.canonical_name.strip(), label
        assert isinstance(ingredient.perishable, bool), label


@pytest.mark.parametrize("provider", PROVIDERS)
def test_web_search_returns_urls(provider: str) -> None:
    key = _key(provider)
    model = _recommended_model(provider, key)
    label = f"{provider} model {model}"
    urls = create_finder(provider, key, model).find_recipe_urls(
        ["chicken", "rice", "broccoli"], 3, []
    )
    assert isinstance(urls, list), label
    assert len(urls) <= 3, label
    for url in urls:
        assert isinstance(url, str), label
        assert url.startswith(("http://", "https://")), f"{label}: {url!r}"
