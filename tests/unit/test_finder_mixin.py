from collections.abc import Sequence

from mealie_manager.clients.llm.base import FinderMixin


def _held(finder: FinderMixin) -> Sequence[str]:
    return finder._avoided_dishes


def test_default_is_empty() -> None:
    assert _held(FinderMixin()) == ()


def test_avoid_dishes_replaces_and_empty_clears() -> None:
    finder = FinderMixin()
    finder.avoid_dishes(["a", "b"])
    assert _held(finder) == ("a", "b")
    finder.avoid_dishes(["c"])
    assert _held(finder) == ("c",)
    finder.avoid_dishes(())
    assert _held(finder) == ()
