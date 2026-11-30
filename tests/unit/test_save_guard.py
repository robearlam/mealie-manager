from mealie_manager.db.models import PlanSlot
from mealie_manager.services.save import MISSING_NAME, _problem, _writable
from mealie_manager.services.save_guard import SaveGuard


def test_second_acquire_fails_until_release() -> None:
    guard = SaveGuard()
    assert guard.acquire(1)
    assert not guard.acquire(1)
    assert guard.acquire(2)
    guard.release(1)
    assert guard.acquire(1)


def test_release_of_an_unknown_plan_is_harmless() -> None:
    SaveGuard().release(5)


def _slot(kind: str, recipe_id: str | None = "r-1", name: str | None = "Stew") -> PlanSlot:
    return PlanSlot(kind=kind, mealie_recipe_id=recipe_id, recipe_name=name)


def test_writable_covers_recipe_and_leftover_rows_with_a_recipe_id() -> None:
    assert _writable(_slot("recipe"))
    assert _writable(_slot("leftover"))
    assert not _writable(_slot("empty", None, None))
    assert not _writable(_slot("recipe", None))


def test_problem_flags_only_a_nameless_leftover() -> None:
    assert _problem(_slot("recipe")) is None
    assert _problem(_slot("leftover")) is None
    assert _problem(_slot("leftover", name=None)) == MISSING_NAME
    assert _problem(_slot("leftover", name="")) == MISSING_NAME
