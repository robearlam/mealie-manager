from collections.abc import Sequence

from mealie_manager.clients.llm.base import FinderMixin
from mealie_manager.domain.levels import Preference
from mealie_manager.domain.models import Meal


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


def test_prefer_replaces_and_empty_clears() -> None:
    finder = FinderMixin()
    assert (finder._preferences, finder._meals) == ((), ())
    finder.prefer([Preference.LOWER_COST], [Meal.LUNCH])
    assert (finder._preferences, finder._meals) == ((Preference.LOWER_COST,), (Meal.LUNCH,))
    finder.prefer([Preference.HIGHER_PROTEIN], [Meal.DINNER])
    assert (finder._preferences, finder._meals) == ((Preference.HIGHER_PROTEIN,), (Meal.DINNER,))
    finder.prefer((), ())
    assert (finder._preferences, finder._meals) == ((), ())
