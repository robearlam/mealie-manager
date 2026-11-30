import datetime as dt

from fastapi import FastAPI
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.repositories import PlanRepository
from mealie_manager.domain.models import LeftoverMode, Meal, PlanRequest
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from tests.fakes.fake_mealie import FakeMealie

START = dt.date(2026, 11, 30)


def _service(session: Session, fake: FakeMealie, clock: Clock) -> PlanService:
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    return PlanService(session, LibraryService(session, client), clock, client)


def _request(
    people: int, mode: LeftoverMode, meals: tuple[Meal, ...] = (Meal.DINNER,)
) -> PlanRequest:
    return PlanRequest(START, 2, people, meals, mode, 3)


def test_leftover_rows_store_kind_source_recipe_and_link(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    stew = fake_mealie.add_recipe("Stew", ["beef"], servings=4)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(_request(2, LeftoverMode.SAME_MEAL))
        rows = PlanRepository(session).slots(plan_id)
        assert [row.kind for row in rows] == ["recipe", "leftover"]
        assert rows[1].mealie_recipe_id == stew.id
        assert rows[1].recipe_name == "Stew"
        assert rows[1].leftover_of_slot_id == rows[0].id
        assert rows[0].leftover_of_slot_id is None


def test_note_only_for_servings_between_zero_and_people(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    for name, servings in (("Small", 2), ("Exact", 4), ("Unknown", None), ("Zero", 0)):
        fake_mealie.add_recipe(name, [name.lower()], servings=servings)
    with app.state.session_factory() as session:
        service = _service(session, fake_mealie, clock)
        plan_id = service.create(PlanRequest(START, 4, 4, (Meal.DINNER,), LeftoverMode.NONE, 3))
        view = service.get(plan_id)
        assert view is not None
        notes = {slot.recipe_name: slot.note for slot in view.slots}
        assert notes == {
            "Small": "serves 2, cooking for 4",
            "Exact": None,
            "Unknown": None,
            "Zero": None,
        }
