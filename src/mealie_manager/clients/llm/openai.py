"""OpenAI adapter: Responses API with the hosted ``web_search`` tool (F06, ADR-007)."""

from collections.abc import Sequence

import httpx2
import openai

from mealie_manager.clients.llm.base import (
    LlmAuthError,
    LlmUnavailableError,
    build_prompt,
    parse_recipe_urls,
)

PROVIDER_NAME = "OpenAI"
TIMEOUT_SECONDS = 60.0


class OpenAiUrlFinder:
    """Finds recipe URLs through OpenAI web search. Implements ``RecipeUrlFinder``."""

    def __init__(
        self, api_key: str, model: str, *, http_client: httpx2.Client | None = None
    ) -> None:
        # The SDK speaks httpx2, not httpx; tests pass a client with a mock transport.
        self.model = model
        self._client = openai.OpenAI(
            api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=0, http_client=http_client
        )

    def __repr__(self) -> str:
        return f"OpenAiUrlFinder(model={self.model!r})"

    def check_key(self) -> None:
        """Make one cheap authenticated request; raise a typed error if it fails (F02)."""
        try:
            self._client.models.list()
        except openai.APIError as exc:
            raise _translate(exc) from exc

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        """Ask for recipe page URLs and keep only the URLs from the reply (F06)."""
        # The web_search tool only has an allow-list, so excluded domains go in the prompt.
        prompt = build_prompt(ingredients, count, exclude_domains)
        try:
            response = self._client.responses.create(
                model=self.model, input=prompt, tools=[{"type": "web_search"}]
            )
        except openai.APIError as exc:
            raise _translate(exc) from exc
        return parse_recipe_urls(response.output_text)


def _translate(exc: openai.APIError) -> LlmAuthError | LlmUnavailableError:
    """Map an SDK error to a typed one that carries no key or response body."""
    if isinstance(exc, openai.AuthenticationError | openai.PermissionDeniedError):
        return LlmAuthError(PROVIDER_NAME)
    if isinstance(exc, openai.APIStatusError):
        return LlmUnavailableError(PROVIDER_NAME, exc.status_code)
    return LlmUnavailableError(PROVIDER_NAME)
