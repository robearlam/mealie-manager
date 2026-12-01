"""The ``RecipeUrlFinder`` protocol, LLM errors, and the shared prompt and reply parser (F06)."""

import json
import re
from collections.abc import Iterable, Sequence
from typing import Protocol

_URL_PATTERN = re.compile(r"""https?://[^\s<>"'\]\[(){}]+""")
_FENCE_PATTERN = re.compile(r"```(?:[a-zA-Z0-9_-]*)\s*\n?(.*?)```", re.DOTALL)
_TRAILING_PUNCTUATION = ".,;:!?)"


class LlmError(Exception):
    """Base for LLM adapter failures. The message is safe to show to the user."""

    @property
    def user_message(self) -> str:
        """Text that can be rendered; never holds a key or response body."""
        return str(self)


class LlmAuthError(LlmError):
    """The provider rejected the API key."""

    def __init__(self, provider_name: str) -> None:
        super().__init__(f"{provider_name} rejected the API key")


class LlmUnavailableError(LlmError):
    """The provider could not be used: timeout, connection failure or an error status."""

    def __init__(self, provider_name: str, status: int | None = None) -> None:
        if status is None:
            super().__init__(f"{provider_name} is unavailable")
        else:
            super().__init__(f"{provider_name} returned an error ({status})")


class LlmModelNotFoundError(LlmError):
    """The provider does not offer the model the app chose (a 404 on that model)."""

    def __init__(self, provider_name: str, model: str) -> None:
        super().__init__(f"{provider_name} doesn't offer the model Mealie Manager uses ({model})")


def pick_model(preferred: Sequence[str], available: Iterable[str]) -> str | None:
    """The first preferred model name that is available, or None when none is (F21)."""
    offered = set(available)
    return next((name for name in preferred if name in offered), None)


def require_model(provider_name: str, model: str | None) -> str:
    """The model to search with; an adapter built without one cannot search."""
    if model is None:
        raise LlmUnavailableError(provider_name)
    return model


class RecipeUrlFinder(Protocol):
    """Asks an LLM with web search for URLs of existing recipe pages (F06)."""

    def check_key(self) -> None:
        """Raise ``LlmAuthError`` or ``LlmUnavailableError`` unless the key works (F02)."""
        ...

    def list_models(self) -> list[str]:
        """Names of the models the key can use (bare, no ``models/`` prefix) (F21)."""
        ...

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        """Return recipe page URLs only, in reply order, de-duplicated."""
        ...


def _collapse(text: str) -> str:
    return " ".join(text.split())


def build_prompt(ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]) -> str:
    """Prompt that asks only for URLs of existing recipe pages (F06)."""
    lines = [
        f"Use web search to find {count} existing recipe web pages that use these ingredients:",
        *(f"- {cleaned}" for item in ingredients if (cleaned := _collapse(item))),
    ]
    domains = [cleaned for domain in exclude_domains if (cleaned := _collapse(domain))]
    if domains:
        lines.append("Do not use pages from these domains:")
        lines.extend(f"- {domain}" for domain in domains)
    lines.append(
        'Reply with the JSON only, in this shape: {"urls": ["https://..."]}. '
        "Each entry must be the address of a real page found by search."
    )
    return "\n".join(lines)


def _dedupe(urls: Sequence[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for url in urls:
        if url not in seen:
            seen.add(url)
            result.append(url)
    return result


def _is_http_url(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def _urls_from_object(value: object) -> list[str] | None:
    if isinstance(value, dict):
        items = value.get("urls")
        if isinstance(items, list):
            return _dedupe([item.strip() for item in items if _is_http_url(item)])
    return None


def _json_candidates(text: str) -> list[str]:
    candidates = [text.strip()]
    candidates.extend(match.strip() for match in _FENCE_PATTERN.findall(text))
    return candidates


def _read_json_urls(text: str) -> list[str] | None:
    decoder = json.JSONDecoder()
    for candidate in _json_candidates(text):
        try:
            found = _urls_from_object(json.loads(candidate))
        except ValueError:
            found = None
        if found is not None:
            return found
    for index, char in enumerate(text):
        if char != "{":
            continue
        try:
            value, _ = decoder.raw_decode(text, index)
        except ValueError:
            continue
        found = _urls_from_object(value)
        if found is not None:
            return found
    return None


def parse_recipe_urls(reply_text: str) -> list[str]:
    """Keep only ``http(s)`` URLs from an LLM reply; discard all other text (F06)."""
    from_json = _read_json_urls(reply_text)
    if from_json is not None:
        return from_json
    cleaned = (match.rstrip(_TRAILING_PUNCTUATION) for match in _URL_PATTERN.findall(reply_text))
    return _dedupe([url for url in cleaned if _is_http_url(url)])
