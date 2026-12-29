"""Anthropic adapter: Messages API with the server-side ``web_search`` tool (F06, ADR-007)."""

from collections.abc import Sequence

import anthropic
import httpx2
from anthropic.types import WebSearchTool20250305Param

from mealie_manager.clients.llm.base import (
    ClassifierMixin,
    DescriberMixin,
    FinderMixin,
    LlmAuthError,
    LlmModelNotFoundError,
    LlmModelRejectedError,
    LlmTruncatedError,
    LlmUnavailableError,
    build_prompt,
    parse_recipe_urls,
    require_model,
)
from mealie_manager.domain.models import ModelInfo

PROVIDER_NAME = "Anthropic"
TIMEOUT_SECONDS = 60.0
MAX_TOKENS = 2048
CLASSIFY_MAX_TOKENS = 8192
MAX_SEARCHES = 5


class AnthropicUrlFinder(ClassifierMixin, DescriberMixin, FinderMixin):
    """Finds recipe URLs through Claude's web search and classifies. Implements
    ``RecipeUrlFinder`` and ``RecipeClassifier``."""

    provider_name = PROVIDER_NAME

    def __init__(
        self, api_key: str, model: str | None, *, http_client: httpx2.Client | None = None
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
        self.list_models()

    def list_models(self) -> list[ModelInfo]:
        """The first page of models the key can use, with created times; one request (ADR-014)."""
        try:
            page = self._client.models.list(limit=1000)
        except anthropic.APIError as exc:
            raise _translate(exc, None) from exc
        return [
            ModelInfo(
                id=model.id,
                created=int(model.created_at.timestamp()) if model.created_at else None,
                generates_content=True,
            )
            for model in page.data
        ]

    def find_recipe_urls(
        self,
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        """Ask for recipe page URLs and keep only the URLs from the reply (F06)."""
        tool: WebSearchTool20250305Param = {
            "type": "web_search_20250305",
            "name": "web_search",
            "max_uses": MAX_SEARCHES,
        }
        if exclude_domains:
            tool["blocked_domains"] = list(exclude_domains)
        prompt = build_prompt(
            ingredients,
            count,
            exclude_domains,
            exclude_urls,
            self._avoided_dishes,
            self._preferences,
            self._meals,
        )
        model = require_model(PROVIDER_NAME, self.model)
        try:
            response = self._client.messages.create(
                model=model,
                max_tokens=MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
                tools=[tool],
            )
        except anthropic.APIError as exc:
            raise _translate(exc, model) from exc
        text = "".join(block.text for block in response.content if block.type == "text")
        return parse_recipe_urls(text)

    def _complete_text(self, prompt: str) -> str:
        """One request with the chosen model and no tools; the reply's text blocks joined."""
        model = require_model(PROVIDER_NAME, self.model)
        try:
            response = self._client.messages.create(
                model=model,
                max_tokens=CLASSIFY_MAX_TOKENS,
                messages=[{"role": "user", "content": prompt}],
            )
        except anthropic.APIError as exc:
            raise _translate(exc, model) from exc
        if response.stop_reason == "max_tokens":
            raise LlmTruncatedError(PROVIDER_NAME)
        return "".join(block.text for block in response.content if block.type == "text")


def _translate(
    exc: anthropic.APIError, model: str | None
) -> LlmAuthError | LlmModelNotFoundError | LlmModelRejectedError | LlmUnavailableError:
    """Map an SDK error to a typed one that carries no key or response body."""
    if isinstance(exc, anthropic.AuthenticationError | anthropic.PermissionDeniedError):
        return LlmAuthError(PROVIDER_NAME)
    if model is not None and isinstance(exc, anthropic.NotFoundError):
        return LlmModelNotFoundError(PROVIDER_NAME, model)
    if model is not None and isinstance(exc, anthropic.BadRequestError):
        return LlmModelRejectedError(model)
    if isinstance(exc, anthropic.APIStatusError):
        return LlmUnavailableError(PROVIDER_NAME, exc.status_code)
    return LlmUnavailableError(PROVIDER_NAME)
