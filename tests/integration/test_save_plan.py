import datetime as dt
import json
import re

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.models import Plan, PlanSlot
from mealie_manager.db.repositories import PlanRepository
from mealie_manager.services.save import SaveService
from tests.acceptance.helpers import page, plan_id, post_plan
from tests.fakes.fake_mealie import FakeMealie

DASH = chr(0x2013)
WRITE_PATHS = ("/api/households/mealplans", "/api/households/shopping/lists")


def _recipes(fake: FakeMealie, count: int) -> None:
    for index in range(count):
        fake.add_recipe(f"Recipe {index}", [f"ingredient {index}"])


def _plan_status(app: FastAPI, pid: int) -> str:
    with app.state.session_factory() as session:
        plan = session.get(Plan, pid)
        assert plan is not None
        return str(plan.status)


def _slot_rows(app: FastAPI, pid: int) -> list[PlanSlot]:
    with app.state.session_factory() as session:
        return list(
            session.scalars(
                select(PlanSlot).where(PlanSlot.plan_id == pid).order_by(PlanSlot.date)
            ).all()
        )


def _is_write_path(path: str) -> bool:
    return path in WRITE_PATHS or (
        path.startswith("/api/households/shopping/lists/") and "/recipe/" in path
    )


def test_save_response_summarises_and_names_the_list(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    created = post_plan(logged_in_client, days=2)
    doc = page(logged_in_client.post(f"/plans/{plan_id(created)}/save"))
    assert doc.text("save-status") == (
        f"Saved 2 of 2 entries. Shopping list: Mealie Manager 2026-12-01{DASH}2026-12-02"
    )
    assert not doc.has("save-warning")


def test_leftover_entry_is_a_note_without_a_recipe_id(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Stew", ["beef"], servings=4)
    created = post_plan(logged_in_client, days=2, leftovers="same_meal")
    logged_in_client.post(f"/plans/{plan_id(created)}/save")
    bodies = [
        json.loads(request.content)
        for request in fake_mealie.writes
        if request.url.path == "/api/households/mealplans"
    ]
    note = next(body for body in bodies if "title" in body)
    assert note == {
        "date": "2026-12-02",
        "entryType": "dinner",
        "title": "Leftovers: Stew",
        "text": "",
    }
    assert "recipeId" not in note


def test_empty_slot_makes_no_entry_and_stays_pending(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    created = post_plan(logged_in_client, days=3)
    known = list(fake_mealie.recipes)
    doc = page(logged_in_client.post(f"/plans/{plan_id(created)}/save"))
    assert len(fake_mealie.mealplans) == 2
    assert fake_mealie.recipes == known
    statuses = {row.kind: row.save_status for row in _slot_rows(app, plan_id(created))}
    assert statuses["empty"] == "pending"
    assert len(doc.matching(re.compile(r"^save-result-"))) == 2


def test_partial_failure_is_stored_and_shown_on_get(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 3)
    created = post_plan(logged_in_client, days=3)
    pid = plan_id(created)
    fake_mealie.fail_mealplan_on(dt.date(2026, 12, 2), "dinner")
    posted = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert posted.text("save-status").startswith("Saved 2 of 3 entries — 1 failed")
    assert _plan_status(app, pid) == "partial"
    failed = [row for row in _slot_rows(app, pid) if row.save_status == "failed"]
    assert [row.save_error for row in failed] == ["Mealie returned an error (500)"]
    failed_recipe = failed[0].mealie_recipe_id
    assert failed_recipe not in fake_mealie.shopping_lists[0].recipe_ids
    assert len(fake_mealie.shopping_lists[0].recipe_ids) == 2

    shown = page(logged_in_client.get(f"/plans/{pid}"))
    for day in ("2026-12-01", "2026-12-02", "2026-12-03"):
        name = f"save-result-{day}-dinner"
        assert shown.text(name) == posted.text(name)
    assert "failed" in shown.text("save-result-2026-12-02-dinner").lower()
    assert shown.has("save-warning")


def test_all_good_saves_mark_the_plan_saved(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    pid = plan_id(post_plan(logged_in_client, days=2))
    assert _plan_status(app, pid) == "draft"
    logged_in_client.post(f"/plans/{pid}/save")
    assert _plan_status(app, pid) == "saved"
    assert {row.save_status for row in _slot_rows(app, pid)} == {"saved"}


def test_second_save_warns_and_makes_a_second_list(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    pid = plan_id(post_plan(logged_in_client, days=2))
    first = page(logged_in_client.post(f"/plans/{pid}/save"))
    second = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert not first.has("save-warning")
    assert "already saved" in second.text("save-warning")
    assert len(fake_mealie.shopping_lists) == 2
    assert page(logged_in_client.get(f"/plans/{pid}")).has("save-warning")


def test_not_connected_writes_nothing(app: FastAPI, authed_client: TestClient) -> None:
    with app.state.session_factory() as session:
        pid = PlanRepository(session).add(
            created_at=dt.datetime(2026, 11, 30, tzinfo=dt.UTC),
            start=dt.date(2026, 12, 1),
            days=1,
            people=2,
            meals=["dinner"],
            leftovers="none",
            seed=1,
            slots=[],
        )
        session.commit()
    response = authed_client.post(f"/plans/{pid}/save")
    assert response.status_code == 200
    assert page(response).text("save-status") == "Connect Mealie in Settings first"


def test_unknown_plan_is_404(logged_in_client: TestClient) -> None:
    assert logged_in_client.post("/plans/9999/save").status_code == 404


def test_unauthenticated_save_redirects(client: TestClient) -> None:
    response = client.post("/plans/1/save", follow_redirects=False)
    assert response.status_code in (302, 303, 307)
    assert response.headers["location"] in ("/setup", "/login")


def test_plan_with_no_recipes_does_nothing(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=2))
    writes_before = len(fake_mealie.writes)
    doc = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert doc.text("save-status") == "Nothing to save — the plan has no recipes"
    assert len(fake_mealie.writes) == writes_before
    assert fake_mealie.shopping_lists == []
    assert _plan_status(app, pid) == "draft"


def test_hx_request_gets_the_plan_section_only(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 1)
    pid = plan_id(post_plan(logged_in_client))
    response = logged_in_client.post(f"/plans/{pid}/save", headers={"HX-Request": "true"})
    assert response.status_code == 200
    assert "<html" not in response.text
    assert page(response).has("save-status")


def test_creating_and_viewing_a_plan_never_write_to_mealie(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    pid = plan_id(post_plan(logged_in_client, days=2))
    logged_in_client.get(f"/plans/{pid}")
    assert fake_mealie.writes == []


def test_save_writes_only_to_the_three_save_endpoints(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _recipes(fake_mealie, 2)
    pid = plan_id(post_plan(logged_in_client, days=2))
    logged_in_client.post(f"/plans/{pid}/save")
    assert fake_mealie.writes
    assert all(_is_write_path(request.url.path) for request in fake_mealie.writes)
    assert all(request.method == "POST" for request in fake_mealie.writes)


# -- service level: list failures and auth failures -------------------------------------------


def _service_plan(app: FastAPI, fake: FakeMealie, clock: Clock, client: TestClient) -> int:
    _recipes(fake, 2)
    return plan_id(post_plan(client, days=2))


def _failing_list_client(fake: FakeMealie, fail_on: str) -> MealieClient:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and fail_on in request.url.path:
            return httpx.Response(500, json={"detail": "boom"})
        return fake.handle(request)

    return MealieClient(fake.base_url, fake.api_key, httpx.MockTransport(handle))


def test_list_create_failure_sets_partial_and_skips_the_adds(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie, clock: Clock
) -> None:
    pid = _service_plan(app, fake_mealie, clock, logged_in_client)
    client = _failing_list_client(fake_mealie, "/shopping/lists")
    with app.state.session_factory() as session:
        outcome = SaveService(session, client, clock).save(pid)
    assert outcome is not None
    assert outcome.plan_status == "partial"
    assert outcome.list_error == "Mealie returned an error (500)"
    assert outcome.saved == 2
    assert len(fake_mealie.mealplans) == 2
    assert _plan_status(app, pid) == "partial"


def test_list_add_failure_sets_partial_and_keeps_going(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie, clock: Clock
) -> None:
    pid = _service_plan(app, fake_mealie, clock, logged_in_client)
    client = _failing_list_client(fake_mealie, "/recipe/")
    with app.state.session_factory() as session:
        outcome = SaveService(session, client, clock).save(pid)
    assert outcome is not None
    assert outcome.plan_status == "partial"
    assert outcome.list_error is not None
    assert len(fake_mealie.shopping_lists) == 1
    assert fake_mealie.shopping_lists[0].recipe_ids == []


def test_rejected_key_fails_every_slot_and_leaves_the_plan_partial(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie, clock: Clock
) -> None:
    pid = _service_plan(app, fake_mealie, clock, logged_in_client)
    client = MealieClient(fake_mealie.base_url, "wrong-key", fake_mealie.transport)
    with app.state.session_factory() as session:
        outcome = SaveService(session, client, clock).save(pid)
    assert outcome is not None
    assert (outcome.saved, outcome.failed) == (0, 2)
    assert outcome.plan_status == "partial"
    assert fake_mealie.mealplans == []
    errors = {row.save_error for row in _slot_rows(app, pid)}
    assert errors == {"Mealie rejected the API key (401)"}


def test_save_of_a_missing_plan_returns_none(
    app: FastAPI, fake_mealie: FakeMealie, clock: Clock
) -> None:
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with app.state.session_factory() as session:
        assert SaveService(session, client, clock).save(404) is None
