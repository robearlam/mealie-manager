"""Live provider smoke tests: real, billed API calls, run by hand.

Run them with the provider keys in the environment::

    ANTHROPIC_API_KEY=... OPENAI_API_KEY=... GEMINI_API_KEY=... uv run pytest tests/smoke -m smoke

A provider's tests skip when its env var (``ANTHROPIC_API_KEY``, ``OPENAI_API_KEY`` or
``GEMINI_API_KEY``) is unset. Every test makes real, billed calls; ``factory/validate`` deselects
them (``-m 'not smoke'``).

``test_preferred_models_are_available`` expects every name in ``config.PREFERRED_MODELS[provider]``
to appear in the provider's ``list_models()``. A wrong name is exactly the failure this check
catches; the failure message names the missing entries, and the fix is to correct
``config.PREFERRED_MODELS``. The other tests use the model the app would pick.
"""

import os

import pytest

from mealie_manager.clients.llm.base import pick_model
from mealie_manager.clients.llm.registry import create_classifier, create_finder
from mealie_manager.config import PREFERRED_MODELS
from mealie_manager.domain.ingredients import IngredientLabel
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


def _chosen_model(provider: str, key: str) -> str:
    available = create_finder(provider, key).list_models()
    model = pick_model(PREFERRED_MODELS[provider], available)
    assert model is not None, f"{provider}: none of {PREFERRED_MODELS[provider]} is available"
    return model


@pytest.mark.parametrize("provider", PROVIDERS)
def test_preferred_models_are_available(provider: str) -> None:
    key = _key(provider)
    available = set(create_finder(provider, key).list_models())
    missing = [name for name in PREFERRED_MODELS[provider] if name not in available]
    assert not missing, f"{provider}: PREFERRED_MODELS entries not listed: {missing}"


@pytest.mark.parametrize("provider", PROVIDERS)
def test_classification_returns_strict_labels(provider: str) -> None:
    key = _key(provider)
    model = _chosen_model(provider, key)
    label = f"{provider} model {model}"
    classifier = create_classifier(provider, key, model)

    recipe = RecipeToClassify("smoke-1", "Chicken and rice bake", ("chicken", "rice"))
    fit = classifier.classify_recipes([recipe])
    assert set(fit) <= {"smoke-1"}, label
    for meals in fit.values():
        assert isinstance(meals, frozenset), label
        assert all(isinstance(meal, Meal) for meal in meals), label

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
    model = _chosen_model(provider, key)
    label = f"{provider} model {model}"
    urls = create_finder(provider, key, model).find_recipe_urls(
        ["chicken", "rice", "broccoli"], 3, []
    )
    assert isinstance(urls, list), label
    assert len(urls) <= 3, label
    for url in urls:
        assert isinstance(url, str), label
        assert url.startswith(("http://", "https://")), f"{label}: {url!r}"
