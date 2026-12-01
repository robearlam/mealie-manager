import pytest

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
from mealie_manager.clients.llm.gemini import GeminiUrlFinder
from mealie_manager.clients.llm.openai import OpenAiUrlFinder
from mealie_manager.clients.llm.registry import (
    PROVIDERS,
    UnknownProviderError,
    create_classifier,
    create_finder,
    provider_spec,
)
from mealie_manager.config import PREFERRED_MODELS


def test_anthropic_spec() -> None:
    spec = provider_spec("anthropic")
    assert (spec.name, spec.display_name) == ("anthropic", "Anthropic")
    assert spec.adapter is AnthropicUrlFinder


def test_openai_and_gemini_specs() -> None:
    openai_spec = provider_spec("openai")
    assert (openai_spec.name, openai_spec.display_name) == ("openai", "OpenAI")
    assert openai_spec.adapter is OpenAiUrlFinder
    gemini_spec = provider_spec("gemini")
    assert (gemini_spec.name, gemini_spec.display_name) == ("gemini", "Gemini")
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
@pytest.mark.parametrize("model", [None, "custom-model"])
def test_create_finder_builds_each_provider_with_the_model_as_given(
    name: str, cls: type[AnthropicUrlFinder | OpenAiUrlFinder | GeminiUrlFinder], model: str | None
) -> None:
    finder = create_finder(name, "test-key", model)
    assert isinstance(finder, cls)
    assert finder.model == model


@pytest.mark.parametrize(
    ("name", "cls"),
    [("anthropic", AnthropicUrlFinder), ("openai", OpenAiUrlFinder), ("gemini", GeminiUrlFinder)],
)
def test_create_classifier_builds_the_same_adapter_with_the_model(
    name: str, cls: type[AnthropicUrlFinder | OpenAiUrlFinder | GeminiUrlFinder]
) -> None:
    classifier = create_classifier(name, "test-key", "custom-model")
    assert isinstance(classifier, cls)
    assert classifier.model == "custom-model"


def test_create_classifier_rejects_an_unknown_provider() -> None:
    with pytest.raises(UnknownProviderError):
        create_classifier("nope", "key")


def test_create_finder_without_a_model_has_none() -> None:
    finder = create_finder("anthropic", "sk-ant-test")
    assert isinstance(finder, AnthropicUrlFinder)
    assert finder.model is None


def test_preferred_models_cover_all_providers_with_bare_distinct_names() -> None:
    assert set(PREFERRED_MODELS) == set(PROVIDERS)
    for names in PREFERRED_MODELS.values():
        assert 2 <= len(names) <= 4
        assert len(set(names)) == len(names)
        assert not any(name.startswith("models/") for name in names)


def test_unknown_provider_raises_typed_error() -> None:
    with pytest.raises(UnknownProviderError) as info:
        provider_spec("nope")
    assert "nope" in info.value.user_message
