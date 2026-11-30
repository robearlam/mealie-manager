"""Anthropic adapter: Messages API with the server-side ``web_search`` tool (F06, ADR-007)."""

from collections.abc import Sequence

import anthropic
import httpx2
from anthropic.types import WebSearchTool20250305Param

from mealie_manager.clients.llm.base import (
    LlmAuthError,
    LlmUnavailableError,
    build_prompt,
    parse_recipe_urls,
)

PROVIDER_NAME = "Anthropic"
TIMEOUT_SECONDS = 60.0
MAX_TOKENS = 2048
MAX_SEARCHES = 5


class AnthropicUrlFinder:
    """Finds recipe URLs through Claude's web search. Implements ``RecipeUrlFinder``."""

    def __init__(
        self, api_key: str, model: str, *, http_client: httpx2.Client | None = None
    ) -> None:
        # The SDK speaks httpx2, not httpx; tests pass a client with a mock transport.
        self.model = model
        self._client = anthropic.Anthropic(
            api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0, http_client=http_client
        )

    def __repr__(self) -> str:
        return f"AnthropicUrlFinder(model={self.model!r})"

    def check_key(self) -> None:
        """Make one cheap authenticated request; raise a typed error if it fails (F02)."""
        try:
            self._client.models.list(limit=1)
        except anthropic.APIError as exc:
            raise _translate(exc) from exc

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        """Ask for recipe page URLs and keep only the URLs from the reply (F06)."""
        tool: WebSearchTool20250305Param = {
            "type": "web_search_20250305",
            "name": "web_search",
            "max_uses": MAX_SEARCHES,
        }
        if exclude_domains:
            tool["blocked_domains"] = list(exclude_domains)
        prompt = build_prompt(ingredients, count, exclude_domains)
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
                tools=[tool],
            )
        except anthropic.APIError as exc:
            raise _translate(exc) from exc
        text = "".join(block.text for block in response.content if block.type == "text")
        return parse_recipe_urls(text)


def _translate(exc: anthropic.APIError) -> LlmAuthError | LlmUnavailableError:
    """Map an SDK error to a typed one that carries no key or response body."""
    if isinstance(exc, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return LlmAuthError(PROVIDER_NAME)
    if isinstance(exc, anthropic.APIStatusError):
        return LlmUnavailableError(PROVIDER_NAME, exc.status_code)
    return LlmUnavailableError(PROVIDER_NAME)
