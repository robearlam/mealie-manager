"""The first plan after the levels release re-reads every recipe once (ADR-029)."""

import datetime as dt
from collections.abc import Callable

from fastapi import FastAPI
from sqlalchemy import update
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.models import AppSettings
from mealie_manager.db.repositories import RecipeCacheRepository, SettingsRepository
from mealie_manager.domain.models import LeftoverMode, Meal, PlanRequest
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from tests.fakes.fake_mealie import FakeMealie

REQUEST = PlanRequest(dt.date(2026, 11, 30), 2, 2, (Meal.DINNER,), LeftoverMode.NONE, 3)


def _service(session: Session, fake: FakeMealie, clock: Clock) -> PlanService:
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    return PlanService(session, LibraryService(session, client), clock, client)


def _flags(session: Session) -> tuple[bool, bool]:
    row = SettingsRepository(session).get()
    return row.tags_reread_done, row.nutrition_reread_done


def _detail_gets(fake: FakeMealie) -> int:
    return sum(
        1 for r in fake.requests if r.method == "GET" and r.url.path.startswith("/api/recipes/")
    )


def _levels(session: Session) -> set[tuple[str, str | None, str | None]]:
    return {
        (row.name, row.calorie_level, row.protein_level)
        for row in RecipeCacheRepository(session).all()
    }


def _library(fake: FakeMealie) -> None:
    fake.add_recipe("Soup", ["leek"], calories="350 kcal", protein="32 g")
    fake.add_recipe("Stew", ["beef"], calories="800 kcal")


EXPECTED = {("Soup", "low", "high"), ("Stew", "high", None)}


def test_one_read_per_recipe_stores_the_levels_then_none(
    app: FastAPI,
    fake_mealie: FakeMealie,
    clock: Clock,
    reset_nutrition_reread: Callable[[], None],
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        service.create(REQUEST)
        reset_nutrition_reread()
        session.expire_all()
        fake_mealie.requests.clear()

        service.create(REQUEST)

        assert _detail_gets(fake_mealie) == 2
        assert _levels(session) == EXPECTED
        assert _flags(session) == (True, True)
        fake_mealie.requests.clear()
        service.create(REQUEST)
        assert _detail_gets(fake_mealie) == 0


def test_regenerate_re_reads_too(
    app: FastAPI,
    fake_mealie: FakeMealie,
    clock: Clock,
    reset_nutrition_reread: Callable[[], None],
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(REQUEST)
        reset_nutrition_reread()
        session.expire_all()
        fake_mealie.requests.clear()

        assert service.regenerate(plan_id, seed=5)

        assert _detail_gets(fake_mealie) == 2
        assert _levels(session) == EXPECTED


def test_a_failed_read_keeps_both_flags_false_and_is_retried(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    fake_mealie.fail_detail_on("stew")
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        service.create(REQUEST)
        assert _flags(session) == (False, False)
        fake_mealie.allow_detail_on("stew")

        service.create(REQUEST)

        assert _flags(session) == (True, True)
        assert _levels(session) == EXPECTED


def test_both_flags_false_still_reads_each_recipe_once(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    _library(fake_mealie)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        service.create(REQUEST)
        session.execute(
            update(AppSettings).values(tags_reread_done=False, nutrition_reread_done=False)
        )
        session.commit()
        fake_mealie.requests.clear()

        service.create(REQUEST)

        assert _detail_gets(fake_mealie) == 2
