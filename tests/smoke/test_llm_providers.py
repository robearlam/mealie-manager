"""Live provider smoke tests: real, billed API calls, run by hand with `pytest -m smoke`."""

import os

import pytest

from mealie_manager.clients.llm.registry import create_finder
from mealie_manager.config import DEFAULT_MODELS

pytestmark = pytest.mark.smoke


def _api_key(env_var: str) -> str:
    key = os.environ.get(env_var, "").strip()
    if not key:
        pytest.skip(f"{env_var} not set")
    return key


def _smoke(provider: str, env_var: str) -> None:
    key = _api_key(env_var)
    finder = create_finder(provider, key)
    label = f"{provider} default model {DEFAULT_MODELS[provider]}"
    finder.check_key()
    urls = finder.find_recipe_urls(["chicken", "rice", "broccoli"], 3, [])
    assert isinstance(urls, list), label
    assert len(urls) <= 3, label
    for url in urls:
        assert isinstance(url, str), label
        assert url.startswith(("http://", "https://")), f"{label}: {url!r}"


def test_anthropic_returns_recipe_urls() -> None:
    _smoke("anthropic", "ANTHROPIC_API_KEY")


def test_openai_returns_recipe_urls() -> None:
    _smoke("openai", "OPENAI_API_KEY")


def test_gemini_returns_recipe_urls() -> None:
    _smoke("gemini", "GEMINI_API_KEY")
