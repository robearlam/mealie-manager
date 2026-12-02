"""Which of a key's models to offer, in what order, and which one to recommend (ADR-014, N1).

The app never names a model. It recognises a family by a marker in the id (``haiku``, ``mini``,
``flash-lite``) and recommends the newest model of that family from the key's own list.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from mealie_manager.domain.models import ModelInfo

_OPENAI_CHAT = re.compile(r"^(gpt-|o\d)")
_OPENAI_NOT_CHAT = ("audio", "realtime", "tts", "transcribe", "image", "embedding", "search")


@dataclass(frozen=True, slots=True)
class ModelChoices:
    """The models to offer (newest first), the recommended one if any, and the default pick."""

    models: tuple[ModelInfo, ...]
    recommended: str | None
    selected: str


def _is_chat(provider: str, model: ModelInfo) -> bool:
    if not model.generates_content:
        return False
    if provider == "openai":
        name = model.id.lower()
        return bool(_OPENAI_CHAT.match(name)) and not any(w in name for w in _OPENAI_NOT_CHAT)
    return True


def chat_models(provider: str, models: Sequence[ModelInfo]) -> list[ModelInfo]:
    """The chat-capable models, newest first (created date where every one has it, else id)."""
    kept = [model for model in models if _is_chat(provider, model)]
    if kept and all(model.created is not None for model in kept):
        return sorted(kept, key=lambda m: (m.created or 0, m.id), reverse=True)
    return sorted(kept, key=lambda m: m.id, reverse=True)


def _first_with(
    chat: Sequence[ModelInfo], marker: str, *, without: str | None = None
) -> str | None:
    for model in chat:
        name = model.id.lower()
        if marker in name and (without is None or without not in name):
            return model.id
    return None


def recommend(provider: str, chat: Sequence[ModelInfo]) -> str | None:
    """The newest light model by family, or None when no family matches (N1)."""
    match provider:
        case "anthropic":
            return _first_with(chat, "haiku")
        case "openai":
            return _first_with(chat, "mini", without="nano")
        case "gemini":
            return _first_with(chat, "flash-lite") or _first_with(chat, "flash")
    return None


def choices(provider: str, models: Sequence[ModelInfo]) -> ModelChoices | None:
    """The offer for a key's models, or None when none of them is a chat model."""
    chat = chat_models(provider, models)
    if not chat:
        return None
    recommended = recommend(provider, chat)
    return ModelChoices(tuple(chat), recommended, recommended or chat[0].id)
