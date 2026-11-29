"""Fake ``RecipeUrlFinder`` (ADR-007). Structurally compatible; does not import clients.llm."""

from collections.abc import Sequence
from dataclasses import dataclass, field


class FakeLlmAuthError(Exception):
    """Stands in for ``LlmAuthError`` until the real client exists."""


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
    rejected_keys: set[str] = field(default_factory=set)

    def check_key(self) -> None:
        if self.api_key in self.rejected_keys:
            raise FakeLlmAuthError(f"{self.provider} rejected the API key")

    def find_recipe_urls(
        self, ingredients: Sequence[str], count: int, exclude_domains: Sequence[str]
    ) -> list[str]:
        self.check_key()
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
