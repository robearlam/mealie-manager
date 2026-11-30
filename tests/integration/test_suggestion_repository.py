import datetime as dt
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import delete
from sqlalchemy.orm import Session

from mealie_manager.db.models import PlanSlot
from mealie_manager.db.repositories import (
    DeniedUrlRepository,
    PlanRepository,
    SuggestionRepository,
)
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations

NOW = dt.datetime(2026, 11, 30, tzinfo=dt.UTC)


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    path = tmp_path / "t.db"
    run_migrations(path)
    with make_session_factory(make_engine(path))() as db:
        yield db


def _plan(session: Session) -> int:
    plan_id = PlanRepository(session).add(
        created_at=NOW,
        start=dt.date(2026, 12, 1),
        days=1,
        people=2,
        meals=["dinner"],
        leftovers="none",
        seed=1,
        slots=[],
    )
    return plan_id


def _slot(session: Session, plan_id: int) -> int:
    row = PlanSlot(plan_id=plan_id, date=dt.date(2026, 12, 1), meal="dinner", kind="empty")
    session.add(row)
    session.flush()
    return row.id


def _add(repo: SuggestionRepository, plan_id: int, target_slot_id: int | None = None) -> int:
    return repo.add(
        plan_id=plan_id,
        url="https://example.com/a",
        domain="example.com",
        title="A",
        servings=None,
        ingredients=["1 cup rice", "salt"],
        placement="fill",
        target_slot_id=target_slot_id,
    )


def test_add_then_read_back_round_trips(session: Session) -> None:
    plan_id = _plan(session)
    repo = SuggestionRepository(session)
    sid = _add(repo, plan_id)
    [row] = repo.for_plan(plan_id)
    assert repo.get(sid) is row
    assert (row.url, row.domain, row.title, row.servings) == (
        "https://example.com/a",
        "example.com",
        "A",
        None,
    )
    assert row.ingredients == ["1 cup rice", "salt"]
    assert (row.status, row.placement, row.target_slot_id) == ("pending", "fill", None)
    assert repo.get(999) is None


def test_set_status_keeps_and_stores_recipe_id(session: Session) -> None:
    repo = SuggestionRepository(session)
    sid = _add(repo, _plan(session))
    repo.set_status(sid, "approved", mealie_recipe_id="r1")
    repo.set_status(sid, "auto_imported")
    session.expire_all()
    row = repo.get(sid)
    assert row is not None
    assert (row.status, row.mealie_recipe_id) == ("auto_imported", "r1")


def test_delete_removes_only_that_suggestion(session: Session) -> None:
    repo = SuggestionRepository(session)
    plan = _plan(session)
    first, second = _add(repo, plan), _add(repo, plan)
    repo.delete(first)
    assert [row.id for row in repo.for_plan(plan)] == [second]


def test_delete_for_plan_leaves_other_plans(session: Session) -> None:
    repo = SuggestionRepository(session)
    first, second = _plan(session), _plan(session)
    _add(repo, first)
    _add(repo, second)
    repo.delete_for_plan(first)
    assert repo.for_plan(first) == []
    assert len(repo.for_plan(second)) == 1


def test_deleting_the_plan_deletes_its_suggestions(session: Session) -> None:
    repo = SuggestionRepository(session)
    plan_id = _plan(session)
    _add(repo, plan_id)
    session.commit()
    plan = PlanRepository(session).get(plan_id)
    assert plan is not None
    session.delete(plan)
    session.commit()
    assert repo.for_plan(plan_id) == []


def test_deleting_the_target_slot_nulls_the_target(session: Session) -> None:
    repo = SuggestionRepository(session)
    plan_id = _plan(session)
    slot_id = _slot(session, plan_id)
    sid = _add(repo, plan_id, target_slot_id=slot_id)
    session.commit()
    session.execute(delete(PlanSlot).where(PlanSlot.id == slot_id))
    session.commit()
    session.expire_all()
    row = repo.get(sid)
    assert row is not None
    assert row.target_slot_id is None


def test_denied_urls_add_check_clear(session: Session) -> None:
    repo = DeniedUrlRepository(session)
    assert not repo.is_denied("https://example.com/a")
    repo.add("https://example.com/a", NOW)
    repo.add("https://example.com/a", NOW)
    repo.add("https://example.com/b", NOW)
    assert repo.is_denied("https://example.com/a")
    assert repo.clear() == 2
    assert not repo.is_denied("https://example.com/a")
