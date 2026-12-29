"""Provider registry: the one place that knows adapter classes (F02)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
from mealie_manager.clients.llm.base import (
    LlmAdapter,
    LlmError,
    PlanDescriber,
    RecipeClassifier,
    RecipeUrlFinder,
)
from mealie_manager.clients.llm.gemini import GeminiUrlFinder
from mealie_manager.clients.llm.openai import OpenAiUrlFinder


class UnknownProviderError(LlmError):
    """The provider id is not in the registry."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown LLM provider: {name}")


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """A supported provider: id, label and adapter factory."""

    name: str
    display_name: str
    adapter: Callable[[str, str | None], LlmAdapter]  # (api_key, model)


PROVIDERS: Mapping[str, ProviderSpec] = {
    "anthropic": ProviderSpec(
        name="anthropic", display_name="Anthropic", adapter=AnthropicUrlFinder
    ),
    "openai": ProviderSpec(name="openai", display_name="OpenAI", adapter=OpenAiUrlFinder),
    "gemini": ProviderSpec(name="gemini", display_name="Gemini", adapter=GeminiUrlFinder),
}


def provider_spec(name: str) -> ProviderSpec:
    """Look up a provider, raising ``UnknownProviderError`` if unsupported."""
    try:
        return PROVIDERS[name]
    except KeyError:
        raise UnknownProviderError(name) from None


def create_finder(name: str, api_key: str, model: str | None = None) -> RecipeUrlFinder:
    """Build a finder; without a model it can list models but not search (F21)."""
    return provider_spec(name).adapter(api_key, model)


def create_classifier(name: str, api_key: str, model: str | None = None) -> RecipeClassifier:
    """Build a classifier; it needs a model to make any request (N2)."""
    return provider_spec(name).adapter(api_key, model)


def create_describer(name: str, api_key: str, model: str | None = None) -> PlanDescriber:
    """Build a describer; it needs a model to make any request (F81)."""
    return provider_spec(name).adapter(api_key, model)
