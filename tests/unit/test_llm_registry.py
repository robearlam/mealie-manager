import pytest

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
from mealie_manager.clients.llm.gemini import GeminiUrlFinder
from mealie_manager.clients.llm.openai import OpenAiUrlFinder
from mealie_manager.clients.llm.registry import (
    PROVIDERS,
    UnknownProviderError,
    create_finder,
    provider_spec,
)
from mealie_manager.config import (
    DEFAULT_ANTHROPIC_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_MODELS,
    DEFAULT_OPENAI_MODEL,
)


def test_anthropic_spec() -> None:
    spec = provider_spec("anthropic")
    assert (spec.name, spec.display_name) == ("anthropic", "Anthropic")
    assert spec.default_model == "claude-sonnet-4-5"
    assert spec.adapter is AnthropicUrlFinder


def test_openai_and_gemini_specs() -> None:
    openai_spec = provider_spec("openai")
    assert (openai_spec.name, openai_spec.display_name) == ("openai", "OpenAI")
    assert openai_spec.default_model == DEFAULT_OPENAI_MODEL
    assert openai_spec.adapter is OpenAiUrlFinder
    gemini_spec = provider_spec("gemini")
    assert (gemini_spec.name, gemini_spec.display_name) == ("gemini", "Gemini")
    assert gemini_spec.default_model == DEFAULT_GEMINI_MODEL
    assert gemini_spec.adapter is GeminiUrlFinder


def test_exactly_three_providers() -> None:
    assert set(PROVIDERS) == {"anthropic", "openai", "gemini"}


@pytest.mark.parametrize("name", ["nope", "claude", "OpenAI", ""])
def test_other_names_are_unknown(name: str) -> None:
    with pytest.raises(UnknownProviderError):
        provider_spec(name)


@pytest.mark.parametrize(
    ("name", "cls"),
    [("anthropic", AnthropicUrlFinder), ("openai", OpenAiUrlFinder), ("gemini", GeminiUrlFinder)],
)
@pytest.mark.parametrize("model", [None, "", "custom-model"])
def test_create_finder_builds_each_provider(
    name: str, cls: type[AnthropicUrlFinder | OpenAiUrlFinder | GeminiUrlFinder], model: str | None
) -> None:
    finder = create_finder(name, "test-key", model)
    assert isinstance(finder, cls)
    assert finder.model == (model or provider_spec(name).default_model)


def test_default_models_cover_all_providers() -> None:
    assert DEFAULT_MODELS == {
        "anthropic": DEFAULT_ANTHROPIC_MODEL,
        "openai": DEFAULT_OPENAI_MODEL,
        "gemini": DEFAULT_GEMINI_MODEL,
    }
    assert DEFAULT_OPENAI_MODEL == "gpt-5"
    assert DEFAULT_GEMINI_MODEL == "gemini-2.5-flash"


def test_unknown_provider_raises_typed_error() -> None:
    with pytest.raises(UnknownProviderError) as info:
        provider_spec("nope")
    assert "nope" in info.value.user_message


@pytest.mark.parametrize("model", [None, "", "   "])
def test_blank_model_uses_default(model: str | None) -> None:
    finder = create_finder("anthropic", "sk-ant-test", model)
    assert isinstance(finder, AnthropicUrlFinder)
    assert finder.model == DEFAULT_ANTHROPIC_MODEL


def test_explicit_model_is_used() -> None:
    finder = create_finder("anthropic", "sk-ant-test", "custom-model")
    assert isinstance(finder, AnthropicUrlFinder)
    assert finder.model == "custom-model"
