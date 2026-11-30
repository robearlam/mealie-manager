import pytest

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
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
    assert set(PROVIDERS) == {"anthropic"}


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
