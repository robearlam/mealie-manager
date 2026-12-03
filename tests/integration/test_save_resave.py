"""Saving twice, retrying and editing after a save (T024)."""

import datetime as dt
import re
from typing import Any

import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.db.models import Plan, PlanSlot
from mealie_manager.services.save import SaveService
from tests.acceptance.helpers import page, plan_id, post_plan
from tests.fakes.fake_mealie import FakeMealie

MEALPLANS = "/api/households/mealplans"
STALE_TEXT = "The earlier entry is still in Mealie"
NOTHING_NEW = "Nothing new to save — every entry is already in Mealie"
_OPTION = re.compile(r"^option-")


def _plan(client: TestClient, fake: FakeMealie, days: int = 3) -> tuple[int, Any]:
    for name in ("Apple", "Beans", "Corn", "Dates"):
        fake.add_recipe(name, [name.lower()])
    created = post_plan(client, days=days, seed=3)
    return plan_id(created), page(created)


def _base(doc: Any, day: str) -> str:
    href: str = doc.one(f"swap-{day}-dinner").get("href")
    return href.removesuffix("/options")


def _row(app: FastAPI, pid: int, day: str) -> PlanSlot:
    with app.state.session_factory() as session:
        found: PlanSlot = session.scalars(
            select(PlanSlot).where(
                PlanSlot.plan_id == pid, PlanSlot.date == dt.date.fromisoformat(day)
            )
        ).one()
        return found


def _stored_plan(app: FastAPI, pid: int) -> Plan:
    with app.state.session_factory() as session:
        plan: Plan | None = session.get(Plan, pid)
        assert plan is not None
        return plan


def _calls(fake: FakeMealie, since: int) -> list[tuple[str, str]]:
    """``(method, kind)`` of the writes after the first ``since``, kinds are short names."""
    found: list[tuple[str, str]] = []
    for request in fake.writes[since:]:
        path = request.url.path
        if path == MEALPLANS:
            kind = "entry"
        elif path.startswith(MEALPLANS + "/"):
            kind = "entry-id"
        elif path.endswith("/shopping/lists"):
            kind = "list"
        else:
            kind = "list-add"
        found.append((request.method, kind))
    return found


def _unused_recipe(client: TestClient, doc: Any, day: str) -> str:
    options = client.get(f"{_base(doc, day)}/options")
    return sorted(e.testid.removeprefix("option-") for e in page(options).matching(_OPTION))[0]


def _swap(client: TestClient, doc: Any, day: str) -> str:
    recipe = _unused_recipe(client, doc, day)
    client.post(f"{_base(doc, day)}/swap", data={"recipe_id": recipe})
    return recipe


# -- criteria 1 and 2 ----------------------------------------------------------------------------


def test_retry_writes_only_the_failed_slot_and_adds_it_to_the_same_list(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    fake_mealie.fail_mealplan_on(dt.date(2026, 12, 2), "dinner")
    logged_in_client.post(f"/plans/{pid}/save")
    assert _stored_plan(app, pid).status == "partial"
    before = len(fake_mealie.writes)
    fake_mealie.clear_mealplan_failures()
    retry = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert _calls(fake_mealie, before) == [("POST", "entry"), ("POST", "list-add")]
    assert retry.text("save-status").startswith("Saved 1 of 1 entries")
    assert retry.text("save-result-2026-12-02-dinner") == "Saved"
    assert len(fake_mealie.mealplans) == 3
    assert len(fake_mealie.shopping_lists) == 1
    assert len(fake_mealie.shopping_lists[0].recipe_ids) == 3
    assert _stored_plan(app, pid).status == "saved"


def test_saving_an_unchanged_saved_plan_writes_nothing(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    before = len(fake_mealie.writes)
    again = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert len(fake_mealie.writes) == before
    assert again.text("save-status") == NOTHING_NEW
    assert again.has("save-warning")


# -- criteria 3 and 4 ----------------------------------------------------------------------------


def test_swapping_a_saved_slot_deletes_the_old_entry_and_writes_the_new_one(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    old = _row(app, pid, "2026-12-02")
    assert old.mealie_entry_id is not None
    before = len(fake_mealie.writes)
    new_recipe = _swap(logged_in_client, doc, "2026-12-02")
    page(logged_in_client.post(f"/plans/{pid}/save"))
    assert _calls(fake_mealie, before) == [
        ("DELETE", "entry-id"),
        ("POST", "entry"),
        ("POST", "list-add"),
    ]
    assert fake_mealie.writes[before].url.path == f"{MEALPLANS}/{old.mealie_entry_id}"
    ids = {entry.id for entry in fake_mealie.mealplans}
    recipes = {entry.recipe_id for entry in fake_mealie.mealplans}
    assert old.mealie_entry_id not in ids
    assert new_recipe in recipes
    assert old.mealie_recipe_id not in recipes
    assert len(fake_mealie.mealplans) == 3
    assert _stored_plan(app, pid).stale_entry_ids == []


def test_clearing_a_saved_slot_deletes_its_entry_and_writes_none(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    before = len(fake_mealie.writes)
    logged_in_client.post(f"{_base(doc, '2026-12-03')}/clear")
    result = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert _calls(fake_mealie, before) == [("DELETE", "entry-id")]
    assert len(fake_mealie.mealplans) == 2
    assert result.text("save-status") == "Removed 1 earlier entry from Mealie"
    assert _stored_plan(app, pid).status == "saved"


def test_regenerating_a_saved_plan_deletes_the_old_entries(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    old_ids = {entry.id for entry in fake_mealie.mealplans}
    listed = set(_stored_plan(app, pid).listed_recipe_ids)
    before = len(fake_mealie.writes)
    logged_in_client.post(f"/plans/{pid}/regenerate")
    logged_in_client.post(f"/plans/{pid}/save")
    on_list = fake_mealie.shopping_lists[0].recipe_ids
    assert len(on_list) == len(set(on_list))
    assert listed <= set(_stored_plan(app, pid).listed_recipe_ids)
    calls = _calls(fake_mealie, before)
    assert calls.count(("DELETE", "entry-id")) == 3
    assert calls.count(("POST", "entry")) == 3
    assert {entry.id for entry in fake_mealie.mealplans}.isdisjoint(old_ids)
    assert len(fake_mealie.mealplans) == 3
    assert len(fake_mealie.shopping_lists) == 1


# -- criterion 5 ---------------------------------------------------------------------------------


def test_failed_delete_blocks_the_new_entry_and_the_next_save_retries_it(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    old = _row(app, pid, "2026-12-02")
    assert old.mealie_entry_id is not None
    fake_mealie.fail_delete_on(old.mealie_entry_id)
    new_recipe = _swap(logged_in_client, doc, "2026-12-02")
    before = len(fake_mealie.writes)
    blocked = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert STALE_TEXT in blocked.text("save-result-2026-12-02-dinner")
    assert ("POST", "entry") not in _calls(fake_mealie, before)
    assert old.mealie_entry_id in {entry.id for entry in fake_mealie.mealplans}
    stored = _stored_plan(app, pid)
    assert [item["id"] for item in stored.stale_entry_ids] == [old.mealie_entry_id]
    assert stored.status == "partial"
    assert _row(app, pid, "2026-12-02").save_status == "failed"

    fake_mealie.allow_delete_on(old.mealie_entry_id)
    page(logged_in_client.post(f"/plans/{pid}/save"))
    assert old.mealie_entry_id not in {entry.id for entry in fake_mealie.mealplans}
    assert new_recipe in {entry.recipe_id for entry in fake_mealie.mealplans}
    assert _stored_plan(app, pid).status == "saved"
    assert _stored_plan(app, pid).stale_entry_ids == []


def test_a_404_on_delete_counts_as_already_gone(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    old = _row(app, pid, "2026-12-02")
    fake_mealie.mealplans[:] = [e for e in fake_mealie.mealplans if e.id != old.mealie_entry_id]
    _swap(logged_in_client, doc, "2026-12-02")
    page(logged_in_client.post(f"/plans/{pid}/save"))
    assert _row(app, pid, "2026-12-02").save_status == "saved"
    assert _stored_plan(app, pid).status == "saved"
    assert len(fake_mealie.mealplans) == 3


# -- criteria 6 and 7 ----------------------------------------------------------------------------


def test_the_list_id_is_stored_and_a_swap_adds_one_recipe_to_it(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    assert _stored_plan(app, pid).mealie_list_id is None
    logged_in_client.post(f"/plans/{pid}/save")
    assert _stored_plan(app, pid).mealie_list_id == fake_mealie.shopping_lists[0].id
    new_recipe = _swap(logged_in_client, doc, "2026-12-01")
    logged_in_client.post(f"/plans/{pid}/save")
    assert len(fake_mealie.shopping_lists) == 1
    assert fake_mealie.shopping_lists[0].recipe_ids.count(new_recipe) == 1
    assert len(fake_mealie.shopping_lists[0].recipe_ids) == 4


def _failing_list_client(fake: FakeMealie) -> MealieClient:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and request.url.path.endswith("/shopping/lists"):
            return httpx.Response(500, json={"detail": "boom"})
        return fake.handle(request)

    return MealieClient(fake.base_url, fake.api_key, httpx.MockTransport(handle))


def test_a_failed_list_create_is_retried_once_on_the_next_save(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie, days=2)
    with app.state.session_factory() as session:
        first = SaveService(session, _failing_list_client(fake_mealie)).save(pid)
    assert first is not None
    assert (first.plan_status, first.list_error) == ("partial", "Mealie returned an error (500)")
    assert _stored_plan(app, pid).mealie_list_id is None
    assert _stored_plan(app, pid).listed_recipe_ids == []
    result = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert len(fake_mealie.shopping_lists) == 1
    assert len(fake_mealie.shopping_lists[0].recipe_ids) == 2
    assert sorted(_stored_plan(app, pid).listed_recipe_ids) == sorted(
        fake_mealie.shopping_lists[0].recipe_ids
    )
    assert _stored_plan(app, pid).status == "saved"
    assert result.text("save-status").startswith("Shopping list: ")
    assert len(fake_mealie.mealplans) == 2


def test_no_list_is_made_when_no_recipe_was_written(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie, days=2)
    for day in (dt.date(2026, 12, 1), dt.date(2026, 12, 2)):
        fake_mealie.fail_mealplan_on(day, "dinner")
    result = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert fake_mealie.shopping_lists == []
    assert "Shopping list" not in result.text("save-status")
    assert _stored_plan(app, pid).mealie_list_id is None


def test_a_plan_with_its_only_recipe_cleared_makes_no_list(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie, days=1)
    logged_in_client.post(f"{_base(doc, '2026-12-01')}/clear")
    result = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert result.text("save-status") == "Nothing to save — the plan has no recipes"
    assert fake_mealie.writes == []


# -- shopping-list retry (T058, ADR-018) ---------------------------------------------------------


def _saved_recipe_ids(app: FastAPI, pid: int, days: int = 3) -> list[str]:
    found: list[str] = []
    for day in range(1, days + 1):
        recipe_id = _row(app, pid, f"2026-12-0{day}").mealie_recipe_id
        assert recipe_id is not None
        found.append(recipe_id)
    return found


def test_a_failed_addition_is_retried_and_the_partial_plan_becomes_saved(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    first_id, missed, last_id = _saved_recipe_ids(app, pid)
    failing = [True]

    def handle(request: httpx.Request) -> httpx.Response:
        if failing[0] and request.url.path.endswith(f"/recipe/{missed}"):
            return httpx.Response(500, json={"detail": "boom"})
        return fake_mealie.handle(request)

    app.state.mealie_transport = httpx.MockTransport(handle)
    first = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert "Shopping list failed" in first.text("save-status")
    assert _stored_plan(app, pid).status == "partial"
    assert _stored_plan(app, pid).listed_recipe_ids == [first_id, last_id]

    failing[0] = False
    before = len(fake_mealie.writes)
    retry = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert _calls(fake_mealie, before) == [("POST", "list-add")]
    assert retry.text("save-status").startswith("Shopping list: ")
    assert _stored_plan(app, pid).status == "saved"
    assert _stored_plan(app, pid).listed_recipe_ids == [first_id, last_id, missed]

    before = len(fake_mealie.writes)
    third = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert third.text("save-status") == NOTHING_NEW
    assert len(fake_mealie.writes) == before


def test_each_addition_is_committed_before_the_next(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie, days=2)
    first_id, _second_id = _saved_recipe_ids(app, pid, days=2)
    seen: list[list[str]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and "/recipe/" in request.url.path:
            seen.append(_stored_plan(app, pid).listed_recipe_ids)
        return fake_mealie.handle(request)

    app.state.mealie_transport = httpx.MockTransport(handle)
    logged_in_client.post(f"/plans/{pid}/save")
    assert seen == [[], [first_id]]


def test_a_nothing_new_save_marks_a_complete_partial_plan_saved(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    with app.state.session_factory() as session:
        plan = session.get(Plan, pid)
        assert plan is not None
        plan.status = "partial"
        session.commit()
    before = len(fake_mealie.writes)
    again = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert again.text("save-status") == NOTHING_NEW
    assert len(fake_mealie.writes) == before
    assert _stored_plan(app, pid).status == "saved"


def test_a_recipe_swapped_out_and_back_is_not_added_again(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, doc = _plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    original = _row(app, pid, "2026-12-02").mealie_recipe_id
    assert original is not None
    new_recipe = _swap(logged_in_client, doc, "2026-12-02")
    logged_in_client.post(f"/plans/{pid}/save")
    logged_in_client.post(f"{_base(doc, '2026-12-02')}/swap", data={"recipe_id": original})
    assert _row(app, pid, "2026-12-02").mealie_recipe_id == original
    before = len(fake_mealie.writes)
    logged_in_client.post(f"/plans/{pid}/save")
    assert ("POST", "list-add") not in _calls(fake_mealie, before)
    assert ("POST", "entry") in _calls(fake_mealie, before)
    on_list = fake_mealie.shopping_lists[0].recipe_ids
    assert on_list.count(original) == 1
    assert on_list.count(new_recipe) == 1
    assert {original, new_recipe} <= set(_stored_plan(app, pid).listed_recipe_ids)


# -- criterion 8 ---------------------------------------------------------------------------------


def test_an_overlapping_save_writes_nothing(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie)
    assert app.state.save_guard.acquire(pid)
    response = logged_in_client.post(f"/plans/{pid}/save")
    assert response.status_code == 200
    assert page(response).text("save-status") == "Save already running"
    assert fake_mealie.writes == []
    app.state.save_guard.release(pid)
    done = page(logged_in_client.post(f"/plans/{pid}/save"))
    assert done.text("save-status").startswith("Saved 3 of 3 entries")


def test_the_guard_is_free_again_after_a_save(
    app: FastAPI, logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie, days=1)
    logged_in_client.post(f"/plans/{pid}/save")
    assert app.state.save_guard.acquire(pid)
    app.state.save_guard.release(pid)


def test_the_save_form_disables_its_button_and_drops_repeats(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    pid, _ = _plan(logged_in_client, fake_mealie, days=1)
    doc = page(logged_in_client.get(f"/plans/{pid}"))
    forms = [
        e for e in doc.elements if e.tag == "form" and e.attrs.get("action") == f"/plans/{pid}/save"
    ]
    assert len(forms) == 1
    assert forms[0].attrs["hx-disabled-elt"] == "find button[type=submit]"
    assert forms[0].attrs["hx-sync"] == "this:drop"
