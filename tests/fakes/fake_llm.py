"""Fake ``RecipeUrlFinder`` (ADR-007). It raises the real ``LlmAuthError`` for rejected keys."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from mealie_manager.clients.llm.base import LlmAuthError
from mealie_manager.clients.llm.registry import PROVIDERS


@dataclass(frozen=True)
class FinderCall:
    provider: str
    model: str
    excluded_domains: tuple[str, ...]
    ingredients: tuple[str, ...] = ()
    count: int = 0


@dataclass
class FakeUrlFinder:
    urls: list[str] = field(default_factory=list)
    reply_text: str | None = None
    provider: str = "anthropic"
    model: str = ""
    api_key: str = ""
    calls: list[FinderCall] = field(default_factory=list)
    key_checks: list[str] = field(default_factory=list)
    rejected_keys: set[str] = field(default_factory=set)

    def _reject_if_bad(self) -> None:
        if self.api_key in self.rejected_keys:
            spec = PROVIDERS.get(self.provider)
            raise LlmAuthError(spec.display_name if spec else self.provider)

    def check_key(self) -> None:
        """Record the checked key, then raise ``LlmAuthError`` if it is rejected."""
        self.key_checks.append(self.api_key)
        self._reject_if_bad()

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        self._reject_if_bad()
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
