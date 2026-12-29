"""OpenAI adapter: Responses API with the hosted ``web_search`` tool (F06, ADR-007)."""

from collections.abc import Sequence

import httpx2
import openai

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

PROVIDER_NAME = "OpenAI"
TIMEOUT_SECONDS = 60.0


class OpenAiUrlFinder(ClassifierMixin, DescriberMixin, FinderMixin):
    """Finds recipe URLs through OpenAI web search and classifies. Implements
    ``RecipeUrlFinder`` and ``RecipeClassifier``."""

    provider_name = PROVIDER_NAME

    def __init__(
        self, api_key: str, model: str | None, *, http_client: httpx2.Client | None = None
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
        self.list_models()

    def list_models(self) -> list[ModelInfo]:
        """The models the key can use, with created times; one request (ADR-014)."""
        try:
            page = self._client.models.list()
        except openai.APIError as exc:
            raise _translate(exc, None) from exc
        return [
            ModelInfo(id=model.id, created=model.created, generates_content=True)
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
        # The web_search tool only has an allow-list, so excluded domains go in the prompt.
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
            response = self._client.responses.create(
                model=model, input=prompt, tools=[{"type": "web_search"}]
            )
        except openai.APIError as exc:
            raise _translate(exc, model) from exc
        return parse_recipe_urls(response.output_text)

    def _complete_text(self, prompt: str) -> str:
        """One request with the chosen model and no tools; the reply's output text."""
        model = require_model(PROVIDER_NAME, self.model)
        try:
            response = self._client.responses.create(model=model, input=prompt)
        except openai.APIError as exc:
            raise _translate(exc, model) from exc
        details = response.incomplete_details
        if (
            response.status == "incomplete"
            and details is not None
            and details.reason == "max_output_tokens"
        ):
            raise LlmTruncatedError(PROVIDER_NAME)
        return response.output_text


def _translate(
    exc: openai.APIError, model: str | None
) -> LlmAuthError | LlmModelNotFoundError | LlmModelRejectedError | LlmUnavailableError:
    """Map an SDK error to a typed one that carries no key or response body."""
    if isinstance(exc, openai.AuthenticationError | openai.PermissionDeniedError):
        return LlmAuthError(PROVIDER_NAME)
    if model is not None and isinstance(exc, openai.NotFoundError):
        return LlmModelNotFoundError(PROVIDER_NAME, model)
    if model is not None and isinstance(exc, openai.BadRequestError):
        return LlmModelRejectedError(model)
    if isinstance(exc, openai.APIStatusError):
        return LlmUnavailableError(PROVIDER_NAME, exc.status_code)
    return LlmUnavailableError(PROVIDER_NAME)
