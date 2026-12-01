"""Live provider smoke tests: real, billed API calls, run by hand with `pytest -m smoke`.

The preferred model names in ``PREFERRED_MODELS`` are best guesses until these tests confirm them
against real keys (T039).
"""

import os

import pytest

from mealie_manager.clients.llm.base import pick_model
from mealie_manager.clients.llm.registry import create_classifier, create_finder
from mealie_manager.config import PREFERRED_MODELS
from mealie_manager.domain.models import Meal, RecipeToClassify

pytestmark = pytest.mark.smoke


def _api_key(env_var: str) -> str:
    key = os.environ.get(env_var, "").strip()
    if not key:
        pytest.skip(f"{env_var} not set")
    return key


def _smoke(provider: str, env_var: str) -> None:
    key = _api_key(env_var)
    available = create_finder(provider, key).list_models()
    model = pick_model(PREFERRED_MODELS[provider], available)
    assert model is not None, f"{provider}: none of {PREFERRED_MODELS[provider]} is available"
    label = f"{provider} model {model}"
    finder = create_finder(provider, key, model)
    urls = finder.find_recipe_urls(["chicken", "rice", "broccoli"], 3, [])
    assert isinstance(urls, list), label
    assert len(urls) <= 3, label
    for url in urls:
        assert isinstance(url, str), label
        assert url.startswith(("http://", "https://")), f"{label}: {url!r}"
    recipe = RecipeToClassify("smoke-1", "Chicken and rice bake", ("chicken", "rice"))
    fit = create_classifier(provider, key, model).classify_recipes([recipe])
    assert set(fit) <= {"smoke-1"}, label
    assert all(meals <= set(Meal) for meals in fit.values()), label
    labels = create_classifier(provider, key, model).classify_ingredients(["chicken", "rice"])
    assert set(labels) <= {"chicken", "rice"}, label


def test_anthropic_returns_recipe_urls() -> None:
    _smoke("anthropic", "ANTHROPIC_API_KEY")


def test_openai_returns_recipe_urls() -> None:
    _smoke("openai", "OPENAI_API_KEY")


def test_gemini_returns_recipe_urls() -> None:
    _smoke("gemini", "GEMINI_API_KEY")
