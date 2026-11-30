"""Provider registry: the one place that knows adapter classes and default models (F02)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from mealie_manager.clients.llm.anthropic import AnthropicUrlFinder
from mealie_manager.clients.llm.base import LlmError, RecipeUrlFinder
from mealie_manager.clients.llm.gemini import GeminiUrlFinder
from mealie_manager.clients.llm.openai import OpenAiUrlFinder
from mealie_manager.config import (
    DEFAULT_ANTHROPIC_MODEL,
    DEFAULT_GEMINI_MODEL,
    DEFAULT_OPENAI_MODEL,
)


class UnknownProviderError(LlmError):
    """The provider id is not in the registry."""

    def __init__(self, name: str) -> None:
        super().__init__(f"Unknown LLM provider: {name}")


@dataclass(frozen=True, slots=True)
class ProviderSpec:
    """A supported provider: id, label, default model and adapter factory."""

    name: str
    display_name: str
    default_model: str
    adapter: Callable[[str, str], RecipeUrlFinder]  # (api_key, model)


PROVIDERS: Mapping[str, ProviderSpec] = {
    "anthropic": ProviderSpec(
        name="anthropic",
        display_name="Anthropic",
        default_model=DEFAULT_ANTHROPIC_MODEL,
        adapter=AnthropicUrlFinder,
    ),
    "openai": ProviderSpec(
        name="openai",
        display_name="OpenAI",
        default_model=DEFAULT_OPENAI_MODEL,
        adapter=OpenAiUrlFinder,
    ),
    "gemini": ProviderSpec(
        name="gemini",
        display_name="Gemini",
        default_model=DEFAULT_GEMINI_MODEL,
        adapter=GeminiUrlFinder,
    ),
}


def provider_spec(name: str) -> ProviderSpec:
    """Look up a provider, raising ``UnknownProviderError`` if unsupported."""
    try:
        return PROVIDERS[name]
    except KeyError:
        raise UnknownProviderError(name) from None


def create_finder(name: str, api_key: str, model: str | None = None) -> RecipeUrlFinder:
    """Build a finder; a blank or missing model uses the provider default (F02)."""
    spec = provider_spec(name)
    chosen = (model or "").strip() or spec.default_model
    return spec.adapter(api_key, chosen)
