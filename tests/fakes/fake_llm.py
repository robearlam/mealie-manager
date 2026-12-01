"""Fake ``RecipeUrlFinder`` (ADR-007). It raises the real LLM errors for rejected keys and for a
model the provider does not offer."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from mealie_manager.clients.llm.base import LlmAuthError, LlmModelNotFoundError
from mealie_manager.clients.llm.registry import PROVIDERS


@dataclass(frozen=True)
class FinderCall:
    provider: str
    model: str | None
    excluded_domains: tuple[str, ...]
    ingredients: tuple[str, ...] = ()
    count: int = 0


@dataclass
class FakeUrlFinder:
    urls: list[str] = field(default_factory=list)
    reply_text: str | None = None
    provider: str = "anthropic"
    model: str | None = None
    api_key: str = ""
    calls: list[FinderCall] = field(default_factory=list)
    key_checks: list[str] = field(default_factory=list)
    rejected_keys: set[str] = field(default_factory=set)
    # The models the key can use; None means the provider's whole preferred list.
    available_models: list[str] | None = None
    preferred_models: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    # True makes searches raise ``LlmModelNotFoundError`` the way a provider's 404 does.
    model_missing: bool = False

    def _display_name(self) -> str:
        spec = PROVIDERS.get(self.provider)
        return spec.display_name if spec else self.provider

    def _reject_if_bad(self) -> None:
        if self.api_key in self.rejected_keys:
            raise LlmAuthError(self._display_name())

    def check_key(self) -> None:
        """Record the checked key, then raise ``LlmAuthError`` if it is rejected."""
        self.key_checks.append(self.api_key)
        self._reject_if_bad()

    def list_models(self) -> list[str]:
        """The models the key can use; raises ``LlmAuthError`` for a rejected key."""
        self.check_key()
        if self.available_models is not None:
            return list(self.available_models)
        return list(self.preferred_models.get(self.provider, ()))

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        self._reject_if_bad()
        if self.model_missing:
            raise LlmModelNotFoundError(self._display_name(), self.model or "")
        self.calls.append(
            FinderCall(
                provider=self.provider,
                model=self.model,
                excluded_domains=tuple(exclude_domains),
                ingredients=tuple(ingredients),
                count=count,
            )
        )
        return list(self.urls)
