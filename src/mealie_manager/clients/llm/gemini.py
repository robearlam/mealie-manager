"""Gemini adapter: ``generate_content`` with the Google Search tool (F06, ADR-007)."""

from collections.abc import Sequence

import httpx
import httpx2
from google import genai
from google.genai import errors, types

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

PROVIDER_NAME = "Gemini"
_NAME_PREFIX = "models/"
TIMEOUT_SECONDS = 60.0
API_VERSION = "v1beta"  # the SDK defaults to v1, which lacks the search tool
_BAD_KEY_REASON = "API_KEY_INVALID"
# The SDK does not wrap transport errors; its default client is httpx2, tests use httpx.
_TRANSPORT_ERRORS = (httpx.TransportError, httpx2.TransportError)


class GeminiUrlFinder(ClassifierMixin, DescriberMixin, FinderMixin):
    """Finds recipe URLs through Gemini's Google Search tool and classifies. Implements
    ``RecipeUrlFinder`` and ``RecipeClassifier``."""

    provider_name = PROVIDER_NAME

    def __init__(
        self,
        api_key: str,
        model: str | None,
        *,
        http_client: httpx.Client | httpx2.Client | None = None,
    ) -> None:
        # No retry_options means the SDK makes one attempt per call.
        self.model = model
        options = types.HttpOptions(timeout=int(TIMEOUT_SECONDS * 1000), api_version=API_VERSION)
        if http_client is not None:
            options.httpx_client = http_client
        self._client = genai.Client(api_key=api_key, http_options=options)

    def __repr__(self) -> str:
        return f"GeminiUrlFinder(model={self.model!r})"

    def check_key(self) -> None:
        """Make one cheap authenticated request; raise a typed error if it fails (F02)."""
        self.list_models()

    def list_models(self) -> list[ModelInfo]:
        """The first page of models the key can use, names without ``models/`` (ADR-014)."""
        try:
            pager = self._client.models.list(config=types.ListModelsConfig(page_size=1000))
            found = [model for model in pager.page if model.name]  # one request, no walking
        except (errors.APIError, *_TRANSPORT_ERRORS) as exc:
            raise _translate(exc, None) from exc
        return [
            ModelInfo(
                id=(model.name or "").removeprefix(_NAME_PREFIX),
                created=None,
                generates_content="generateContent" in (model.supported_actions or []),
            )
            for model in found
        ]

    def find_recipe_urls(
        self,
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        """Ask for recipe page URLs and keep only the URLs from the reply (F06)."""
        # Gemini's GoogleSearch tool has no domain filter, so excluded domains go in the prompt.
        prompt = build_prompt(
            ingredients,
            count,
            exclude_domains,
            exclude_urls,
            self._avoided_dishes,
            self._preferences,
            self._meals,
        )
        config = types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
        model = require_model(PROVIDER_NAME, self.model)
        try:
            response = self._client.models.generate_content(
                model=model, contents=prompt, config=config
            )
        except (errors.APIError, *_TRANSPORT_ERRORS) as exc:
            raise _translate(exc, model) from exc
        return parse_recipe_urls(response.text or "")

    def _complete_text(self, prompt: str) -> str:
        """One request with the chosen model and no tools; the reply's text."""
        model = require_model(PROVIDER_NAME, self.model)
        try:
            response = self._client.models.generate_content(model=model, contents=prompt)
        except (errors.APIError, *_TRANSPORT_ERRORS) as exc:
            raise _translate(exc, model) from exc
        found = response.candidates
        if found and found[0].finish_reason == types.FinishReason.MAX_TOKENS:
            raise LlmTruncatedError(PROVIDER_NAME)
        return response.text or ""


def _is_bad_key(exc: errors.APIError) -> bool:
    """Gemini answers a bad key with 400 INVALID_ARGUMENT and reason API_KEY_INVALID."""
    body = exc.details
    error = body.get("error") if isinstance(body, dict) else None
    items = error.get("details") if isinstance(error, dict) else None
    if not isinstance(items, list):
        return False
    return any(isinstance(item, dict) and item.get("reason") == _BAD_KEY_REASON for item in items)


def _translate(
    exc: errors.APIError | httpx.TransportError | httpx2.TransportError, model: str | None
) -> LlmAuthError | LlmModelNotFoundError | LlmModelRejectedError | LlmUnavailableError:
    """Map an SDK or transport error to a typed one that carries no key or response body."""
    if isinstance(exc, errors.APIError):
        if exc.code in (401, 403) or (exc.code == 400 and _is_bad_key(exc)):
            return LlmAuthError(PROVIDER_NAME)
        if exc.code == 404 and model is not None:
            return LlmModelNotFoundError(PROVIDER_NAME, model)
        if exc.code == 400 and model is not None:
            return LlmModelRejectedError(model)
        return LlmUnavailableError(PROVIDER_NAME, exc.code)
    return LlmUnavailableError(PROVIDER_NAME)
