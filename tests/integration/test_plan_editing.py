import datetime as dt
import re
from collections.abc import Callable
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from mealie_manager.db.models import AppSettings, Plan, PlanSlot
from tests.acceptance.helpers import (
    NO_RECIPE,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    recipe_id,
    set_planning,
    slot,
)
from tests.fakes.fake_llm import FakeClassifier
from tests.fakes.fake_mealie import FakeMealie

NOT_ALLOWED = "That recipe can't be used in this slot"
NO_OPTIONS = "No other recipe is allowed here"
NOT_CONNECTED = "Connect Mealie in Settings first"
HX = {"HX-Request": "true"}
OPTION = re.compile(r"^option-")


def _rows(app: FastAPI, pid: int) -> list[PlanSlot]:
    with app.state.session_factory() as session:
        found = session.scalars(select(PlanSlot).where(PlanSlot.plan_id == pid)).all()
        return sorted(found, key=lambda row: (row.date, row.meal))


def _plan(app: FastAPI, pid: int) -> Plan:
    with app.state.session_factory() as session:
        plan: Plan | None = session.get(Plan, pid)
        assert plan is not None
        return plan


def _snapshot(app: FastAPI, pid: int) -> list[tuple[Any, ...]]:
    return [
        (r.id, r.date, r.meal, r.kind, r.mealie_recipe_id, r.recipe_name, r.save_status)
        for r in _rows(app, pid)
    ]


def _base(doc: Any, day: str, meal: str = "dinner") -> str:
    href: str = doc.one(f"swap-{day}-{meal}").get("href")
    return href.removesuffix("/options")


def _option_ids(response: Any) -> set[str]:
    return {e.testid.removeprefix("option-") for e in page(response).matching(OPTION)}


def _disconnect(app: FastAPI) -> None:
    with app.state.session_factory() as session:
        session.execute(update(AppSettings).values(mealie_base_url=None, mealie_api_key_enc=None))
        session.commit()


def _fail_paths(fake: FakeMealie, app: FastAPI, prefix: str) -> None:
    original = fake.handle

    def failing(request: Any) -> Any:
        if request.url.path.startswith(prefix):
            raise httpx.ConnectError("down", request=request)
        return original(request)

    app.state.mealie_transport = httpx.MockTransport(failing)


def _three_day_plan(client: TestClient, fake: FakeMealie, days: int = 2) -> tuple[int, Any]:
    for name in ("Apple", "Beans", "Corn", "Dates"):
        fake.add_recipe(name, [name.lower()])
    created = post_plan(client, days=days, seed=3)
    return plan_id(created), page(created)


def test_options_list_only_allowed_recipes(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    hist = fake_mealie.add_recipe("Hist", ["hist"])
    others = [fake_mealie.add_recipe(n, [n.lower()]) for n in ("Beans", "Corn", "Dates")]
    fake_mealie.add_mealplan(dt.date(2026, 11, 25), recipe=hist)
    created = post_plan(logged_in_client, days=2, seed=3)
    doc = page(created)
    first, second = (recipe_id(slot(doc, d)) for d in ("2026-12-01", "2026-12-02"))
    response = logged_in_client.get(f"{_base(doc, '2026-12-02')}/options")
    assert response.status_code == 200
    expected = {r.id for r in others} - {first, second}
    assert _option_ids(response) == expected
    assert hist.id not in _option_ids(response)


def test_options_say_when_nothing_is_allowed(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Only", ["only"])
    doc = page(post_plan(logged_in_client, days=1))
    response = logged_in_client.get(f"{_base(doc, '2026-12-01')}/options")
    assert _option_ids(response) == set()
    assert NO_OPTIONS in response.text


def test_options_and_swap_work_without_a_saved_connection(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    set_planning(logged_in_client, no_repeat_days=0)
    a = fake_mealie.add_recipe("Apple", ["apple"])
    b = fake_mealie.add_recipe("Beans", ["beans"])
    doc = page(post_plan(logged_in_client, days=1))
    _disconnect(app)
    base = _base(doc, "2026-12-01")
    current = recipe_id(slot(doc, "2026-12-01"))
    other = b.id if current == a.id else a.id
    assert _option_ids(logged_in_client.get(f"{base}/options")) == {other}
    swapped = logged_in_client.post(f"{base}/swap", data={"recipe_id": other})
    assert swapped.status_code == 200
    assert recipe_id(slot(page(swapped), "2026-12-01")) == other


def test_equal_points_are_ordered_by_the_reuse_a_swap_would_give(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Base", ["leek", "rice"], calories="300")
    fake_mealie.add_recipe("Partner", ["leek", "rice"], calories="300")
    alone = fake_mealie.add_recipe("Alone", ["beef"], calories="500")
    sharer = fake_mealie.add_recipe("Sharer", ["leek"], calories="500")
    created = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "2",
            "people": "2",
            "meals": ["dinner"],
            "preferences": ["lower_calorie"],
        },
    )

    response = logged_in_client.get(f"{_base(page(created), '2026-12-02')}/options")

    offered = [e.testid.removeprefix("option-") for e in page(response).matching(OPTION)]
    assert offered == [sharer.id, alone.id]  # by name alone "Alone" would come first


def test_options_are_ordered_by_the_ai_cost_levels(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    pricey = fake_mealie.add_recipe("Apple", ["apple"])
    cheap = [fake_mealie.add_recipe(name, [name.lower()]) for name in ("Beans", "Corn")]
    fake_classifier.levels("Apple", cost="high")
    for recipe in cheap:
        fake_classifier.levels(recipe.name, cost="low")
    link_provider(logged_in_client)
    created = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "1",
            "people": "2",
            "meals": ["dinner"],
            "preferences": ["lower_cost"],
        },
    )
    current = recipe_id(slot(page(created), "2026-12-01"))

    response = logged_in_client.get(f"{_base(page(created), '2026-12-01')}/options")

    offered = [e.testid.removeprefix("option-") for e in page(response).matching(OPTION)]
    (other_cheap,) = [recipe.id for recipe in cheap if recipe.id != current]
    assert offered == [other_cheap, pricey.id]  # by name alone "Apple" would come first


def test_swap_renders_partial_for_htmx_and_full_page_otherwise(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    a = fake_mealie.add_recipe("Apple", ["apple"])
    b = fake_mealie.add_recipe("Beans", ["beans"])
    doc = page(post_plan(logged_in_client, days=1))
    base = _base(doc, "2026-12-01")
    current = recipe_id(slot(doc, "2026-12-01"))
    other = b if current == a.id else a
    partial = logged_in_client.post(f"{base}/swap", data={"recipe_id": other.id}, headers=HX)
    assert partial.status_code == 200
    assert "<html" not in partial.text
    element = slot(page(partial), "2026-12-01")
    assert (kind(element), recipe_id(element), other.name in element.text) == (
        "recipe",
        other.id,
        True,
    )
    back = logged_in_client.post(f"{base}/swap", data={"recipe_id": current})
    assert back.status_code == 200
    assert "<html" in back.text
    assert recipe_id(slot(page(back), "2026-12-01")) == current


def test_disallowed_unknown_and_own_recipe_are_422_and_change_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, doc = _three_day_plan(logged_in_client, fake_mealie)
    base = _base(doc, "2026-12-02")
    before = _snapshot(app, pid)
    blocked = recipe_id(slot(doc, "2026-12-01"))
    own = recipe_id(slot(doc, "2026-12-02"))
    for bad in (blocked, "no-such-recipe", own):
        response = logged_in_client.post(f"{base}/swap", data={"recipe_id": bad})
        assert response.status_code == 422
        assert page(response).text("edit-status") == NOT_ALLOWED
    assert _snapshot(app, pid) == before


def test_clear_empties_the_slot(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, doc = _three_day_plan(logged_in_client, fake_mealie)
    response = logged_in_client.post(f"{_base(doc, '2026-12-02')}/clear")
    assert response.status_code == 200
    element = slot(page(response), "2026-12-02")
    assert (kind(element), element.text) == ("empty", NO_RECIPE)
    row = _rows(app, pid)[1]
    assert (row.kind, row.mealie_recipe_id, row.recipe_name) == ("empty", None, None)


def _leftover_plan(client: TestClient, fake: FakeMealie) -> tuple[Any, Any, Any, Any]:
    big1 = fake.add_recipe("Big1", ["b1"], servings=4)
    big2 = fake.add_recipe("Big2", ["b2"], servings=4)
    small = fake.add_recipe("Small", ["s"], servings=2)
    doc = page(post_plan(client, days=2, leftovers="same_meal", seed=1))
    return doc, big1, big2, small


def test_clearing_a_leftover_keeps_its_source(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc, *_ = _leftover_plan(logged_in_client, fake_mealie)
    assert kind(slot(doc, "2026-12-02")) == "leftover"
    after = page(logged_in_client.post(f"{_base(doc, '2026-12-02')}/clear"))
    assert (kind(slot(after, "2026-12-01")), kind(slot(after, "2026-12-02"))) == (
        "recipe",
        "empty",
    )


def test_clearing_the_source_empties_the_leftover(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc, *_ = _leftover_plan(logged_in_client, fake_mealie)
    after = page(logged_in_client.post(f"{_base(doc, '2026-12-01')}/clear"))
    assert (kind(slot(after, "2026-12-01")), kind(slot(after, "2026-12-02"))) == ("empty", "empty")


def test_swapping_the_source_to_a_small_recipe_empties_the_leftover(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc, _, _, small = _leftover_plan(logged_in_client, fake_mealie)
    response = logged_in_client.post(
        f"{_base(doc, '2026-12-01')}/swap", data={"recipe_id": small.id}
    )
    after = page(response)
    assert kind(slot(after, "2026-12-01")) == "recipe"
    assert kind(slot(after, "2026-12-02")) == "empty"


def test_swapping_the_source_to_another_big_recipe_moves_the_leftover(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    doc, big1, big2, _ = _leftover_plan(logged_in_client, fake_mealie)
    current = recipe_id(slot(doc, "2026-12-01"))
    other = big2 if current == big1.id else big1
    response = logged_in_client.post(
        f"{_base(doc, '2026-12-01')}/swap", data={"recipe_id": other.id}
    )
    target = slot(page(response), "2026-12-02")
    assert kind(target) == "leftover"
    assert target.text == f"Leftovers: {other.name}"


def test_regenerate_changes_the_seed_and_keeps_the_request(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, _ = _three_day_plan(logged_in_client, fake_mealie)
    before = _plan(app, pid)
    response = logged_in_client.post(f"/plans/{pid}/regenerate")
    assert response.status_code == 200
    after = _plan(app, pid)
    assert after.seed != before.seed
    assert (after.start_date, after.days, after.people, after.meals, after.leftovers) == (
        before.start_date,
        before.days,
        before.people,
        before.meals,
        before.leftovers,
    )
    assert len(_rows(app, pid)) == 2
    assert "<html" in response.text
    jobs: list[Callable[[], None]] = []
    app.state.run_launcher = jobs.append
    started = logged_in_client.post(f"/plans/{pid}/regenerate", headers=HX)
    assert 'data-testid="run-overlay"' in started.text
    jobs.pop()()


def test_regenerate_stores_an_explicit_seed_and_ignores_a_bad_one(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, _ = _three_day_plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/regenerate", data={"seed": "424242"})
    assert _plan(app, pid).seed == 424242
    logged_in_client.post(f"/plans/{pid}/regenerate", data={"seed": "banana"})
    assert _plan(app, pid).seed != 424242


def test_regenerate_uses_the_other_recipes_when_there_are_enough(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, _ = _three_day_plan(logged_in_client, fake_mealie)

    def cooked() -> set[str | None]:
        return {r.mealie_recipe_id for r in _rows(app, pid) if r.kind == "recipe"}

    first = cooked()
    assert len(first) == 2
    # The stored plan has no avoid list; it is read from its slots each time (F25).
    logged_in_client.post(f"/plans/{pid}/regenerate")
    second = cooked()
    assert len(second) == 2
    assert not first & second
    logged_in_client.post(f"/plans/{pid}/regenerate")
    assert not second & cooked()


def test_regenerate_without_a_connection_shows_the_message_and_keeps_the_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, _ = _three_day_plan(logged_in_client, fake_mealie)
    before = _snapshot(app, pid)
    seed = _plan(app, pid).seed
    _disconnect(app)
    response = logged_in_client.post(f"/plans/{pid}/regenerate")
    assert response.status_code == 200
    assert page(response).text("edit-status") == NOT_CONNECTED
    assert (_snapshot(app, pid), _plan(app, pid).seed) == (before, seed)


def test_mealie_errors_show_their_message_and_change_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, doc = _three_day_plan(logged_in_client, fake_mealie)
    before = _snapshot(app, pid)
    base = _base(doc, "2026-12-02")
    unreachable = "Could not reach Mealie at https://mealie.example.com"
    _fail_paths(fake_mealie, app, "/api/recipes")
    regenerated = logged_in_client.post(f"/plans/{pid}/regenerate")
    assert (regenerated.status_code, page(regenerated).text("edit-status")) == (200, unreachable)
    _fail_paths(fake_mealie, app, "/api/households/mealplans")
    for response in (
        logged_in_client.get(f"{base}/options"),
        logged_in_client.post(f"{base}/swap", data={"recipe_id": "x"}),
    ):
        assert (response.status_code, page(response).text("edit-status")) == (200, unreachable)
    assert _snapshot(app, pid) == before


def test_edits_after_a_save_reset_only_the_changed_slots(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    pid, doc = _three_day_plan(logged_in_client, fake_mealie)
    logged_in_client.post(f"/plans/{pid}/save")
    assert _plan(app, pid).status == "saved"
    base = _base(doc, "2026-12-02")
    options = _option_ids(logged_in_client.get(f"{base}/options"))
    swapped = logged_in_client.post(f"{base}/swap", data={"recipe_id": sorted(options)[0]})
    assert swapped.status_code == 200
    assert page(swapped).has("save-warning")
    rows = _rows(app, pid)
    assert [r.save_status for r in rows] == ["saved", "pending"]
    assert rows[1].save_error is None
    assert _plan(app, pid).status == "saved"
    assert logged_in_client.post(f"/plans/{pid}/save").status_code == 200
    logged_in_client.post(f"/plans/{pid}/regenerate")
    assert {r.save_status for r in _rows(app, pid)} == {"pending"}
    assert _plan(app, pid).status == "saved"


def _other_plan_slot(client: TestClient, fake: FakeMealie) -> tuple[int, str, str]:
    pid, doc = _three_day_plan(client, fake)
    second = post_plan(client, days=1)
    return pid, _base(doc, "2026-12-01"), _base(page(second), "2026-12-01")


@pytest.mark.parametrize(
    ("method", "suffix", "data"),
    [
        ("get", "/options", None),
        ("post", "/swap", {"recipe_id": "x"}),
        ("post", "/clear", None),
    ],
)
def test_unknown_plan_slot_or_foreign_slot_is_404(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    method: str,
    suffix: str,
    data: dict[str, str] | None,
) -> None:
    pid, own, foreign = _other_plan_slot(logged_in_client, fake_mealie)
    send = getattr(logged_in_client, method)
    kwargs = {} if data is None else {"data": data}
    assert send(f"/plans/9999/slots/1{suffix}", **kwargs).status_code == 404
    assert send(f"/plans/{pid}/slots/999999{suffix}", **kwargs).status_code == 404
    foreign_id = foreign.rsplit("/", 1)[-1]
    assert send(f"/plans/{pid}/slots/{foreign_id}{suffix}", **kwargs).status_code == 404
    assert own.startswith(f"/plans/{pid}/")


def test_regenerate_unknown_plan_is_404(logged_in_client: TestClient) -> None:
    assert logged_in_client.post("/plans/9999/regenerate").status_code == 404


def test_unauthenticated_requests_redirect_to_login(
    authed_client: TestClient, app: FastAPI
) -> None:
    anonymous = TestClient(app, follow_redirects=False)
    for response in (
        anonymous.get("/plans/1/slots/1/options"),
        anonymous.post("/plans/1/slots/1/swap", data={"recipe_id": "x"}),
        anonymous.post("/plans/1/slots/1/clear"),
        anonymous.post("/plans/1/regenerate"),
    ):
        assert response.status_code in (302, 303, 307)
        assert response.headers["location"] == "/login"
