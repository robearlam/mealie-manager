"""The first plan after the tags release re-reads every recipe once (N2, ADR-014)."""

import datetime as dt

from fastapi import FastAPI
from sqlalchemy import update
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.models import AppSettings
from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.domain.models import LeftoverMode, Meal, PlanRequest
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from tests.fakes.fake_mealie import FakeMealie

REQUEST = PlanRequest(dt.date(2026, 11, 30), 2, 2, (Meal.DINNER,), LeftoverMode.NONE, 3)


def _service(session: Session, fake: FakeMealie, clock: Clock) -> PlanService:
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    return PlanService(session, LibraryService(session, client), clock, client)


def _flag(session: Session) -> bool:
    return SettingsRepository(session).get().tags_reread_done


def _detail_gets(fake: FakeMealie) -> int:
    return sum(
        1 for r in fake.requests if r.method == "GET" and r.url.path.startswith("/api/recipes/")
    )


def _library(fake: FakeMealie) -> None:
    fake.add_recipe("Soup", ["leek"])
    fake.add_recipe("Stew", ["beef"])


def test_fresh_install_first_plan_sets_the_flag(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        assert not _flag(session)
        _service(session, fake_mealie, clock).create(REQUEST)
        assert _flag(session)


def test_create_and_regenerate_read_detail_only_until_the_flag_is_set(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(REQUEST)
        assert _flag(session)
        fake_mealie.requests.clear()
        assert service.regenerate(plan_id, seed=5)
        assert _detail_gets(fake_mealie) == 0
        assert _flag(session)


def test_regenerate_does_the_full_read_when_the_flag_is_false(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(REQUEST)
        session.execute(update(AppSettings).values(tags_reread_done=False))
        session.commit()
        fake_mealie.requests.clear()
        assert service.regenerate(plan_id, seed=5)
        assert _detail_gets(fake_mealie) == 2
        assert _flag(session)


def test_failed_read_keeps_the_flag_false_and_still_plans(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    fake_mealie.fail_detail_on("stew")
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(REQUEST)
        assert plan_id
        assert not _flag(session)
        fake_mealie.allow_detail_on("stew")
        service.create(REQUEST)
        assert _flag(session)
