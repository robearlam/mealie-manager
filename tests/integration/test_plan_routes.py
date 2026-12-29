import datetime as dt
import re
from typing import Any

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from mealie_manager.db.models import AppSettings, Plan, PlanSlot, RecipeCache
from tests.acceptance.helpers import (
    NO_RECIPE,
    Page,
    link_provider,
    link_with_model,
    page,
    plan_id,
    post_plan,
    slots,
)
from tests.fakes.fake_mealie import FakeMealie


def _rows(app: FastAPI, model: type[Any]) -> list[Any]:
    with app.state.session_factory() as session:
        found: Session = session
        return list(found.scalars(select(model)).all())


def _value(doc: Page, name: str) -> str | None:
    return doc.named("input", name)[0].attrs.get("value")


def _checked(doc: Page, name: str) -> list[str | None]:
    return [e.attrs.get("value") for e in doc.named("input", name) if "checked" in e.attrs]


def _radio(doc: Page, value: str) -> Any:
    (found,) = [e for e in doc.named("input", "leftovers") if e.attrs.get("value") == value]
    return found


# -- GET / ---------------------------------------------------------------------------------


def test_form_defaults(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/"))
    assert _value(doc, "start") == "2026-12-01"
    assert _value(doc, "days") == "7"
    assert _value(doc, "people") == "2"
    assert _value(doc, "seed") == ""
    assert doc.named("input", "seed")[0].attrs["type"] == "hidden"
    assert _checked(doc, "meals") == ["dinner"]
    assert _checked(doc, "leftovers") == ["none"]
    assert [e.attrs["value"] for e in doc.named("input", "meals")] == [
        "breakfast",
        "lunch",
        "dinner",
    ]
    assert doc.has("plan-form")


def test_rerender_keeps_other_values(logged_in_client: TestClient) -> None:
    response = logged_in_client.get(
        "/",
        params={
            "start": "2027-01-05",
            "days": "3",
            "people": "5",
            "meals": ["lunch", "dinner"],
            "leftovers": "next_day_lunch",
        },
    )
    doc = page(response)
    assert _value(doc, "start") == "2027-01-05"
    assert (_value(doc, "days"), _value(doc, "people")) == ("3", "5")
    assert _checked(doc, "meals") == ["lunch", "dinner"]
    assert _checked(doc, "leftovers") == ["next_day_lunch"]
    assert "disabled" not in _radio(doc, "next_day_lunch").attrs


def test_unchecking_every_meal_stays_unchecked(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/", params={"start": "2026-12-01", "days": "7"}))
    assert _checked(doc, "meals") == []
    assert "disabled" in _radio(doc, "next_day_lunch").attrs


def test_next_day_lunch_without_lunch_falls_back_to_none(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/", params={"meals": "dinner", "leftovers": "next_day_lunch"}))
    assert _checked(doc, "leftovers") == ["none"]
    assert "disabled" in _radio(doc, "next_day_lunch").attrs


def test_bad_query_values_fall_back_to_defaults(logged_in_client: TestClient) -> None:
    response = logged_in_client.get(
        "/", params={"start": "nope", "days": "99", "people": "x", "leftovers": "weird"}
    )
    assert response.status_code == 200
    doc = page(response)
    assert (_value(doc, "start"), _value(doc, "days"), _value(doc, "people")) == (
        "2026-12-01",
        "7",
        "2",
    )
    assert _checked(doc, "leftovers") == ["none"]


def test_signed_and_non_ascii_digit_query_values_fall_back_to_defaults(
    logged_in_client: TestClient,
) -> None:
    response = logged_in_client.get("/", params={"days": "+5", "people": "٣"})
    doc = page(response)
    assert (_value(doc, "days"), _value(doc, "people")) == ("7", "2")


def test_htmx_gets_partial_with_same_form_markup(logged_in_client: TestClient) -> None:
    partial = logged_in_client.get("/", headers={"HX-Request": "true"})
    full = logged_in_client.get("/")
    assert "<html" not in partial.text
    assert "<html" in full.text
    assert partial.text.strip() in full.text


def test_form_offers_htmx_rerender_on_change(logged_in_client: TestClient) -> None:
    form = page(logged_in_client.get("/")).one("plan-form")
    assert form.attrs["hx-get"] == "/"
    assert form.attrs["hx-trigger"] == "change[target.name != 'description']"
    assert form.attrs["hx-params"] == "not description"
    assert form.attrs["action"] == "/plans"
    assert form.attrs["method"] == "post"


# -- POST /plans ---------------------------------------------------------------------------


def test_valid_post_redirects_and_stores_the_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    response = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "2",
            "people": "3",
            "meals": ["dinner", "breakfast"],
            "leftovers": "none",
            "seed": "99",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    (plan,) = _rows(app, Plan)
    assert response.headers["location"] == f"/plans/{plan.id}"
    assert plan.start_date == dt.date(2026, 12, 1)
    assert (plan.days, plan.people, plan.seed, plan.status) == (2, 3, 99, "draft")
    assert plan.meals == ["breakfast", "dinner"]
    assert plan.leftovers == "none"
    assert plan.created_at.replace(tzinfo=dt.UTC) == dt.datetime(2026, 11, 30, tzinfo=dt.UTC)
    stored = _rows(app, PlanSlot)
    assert len(stored) == 4
    assert sorted(row.kind for row in stored) == ["empty", "empty", "empty", "recipe"]
    (cooked,) = [row for row in stored if row.kind == "recipe"]
    assert cooked.recipe_name == "Soup"
    assert cooked.mealie_recipe_id


def test_plan_page_has_one_empty_slot_per_day_and_meal_in_order(
    logged_in_client: TestClient,
) -> None:
    response = post_plan(logged_in_client, days=2, meals=["dinner", "breakfast", "lunch"])
    assert response.status_code == 200
    assert plan_id(response) > 0
    doc = page(response)
    found = slots(doc)
    assert len(found) == 6
    assert {element.get("data-kind") for element in found.values()} == {"empty"}
    assert all("data-recipe-id" not in element.attrs for element in found.values())
    assert all(element.text == NO_RECIPE for element in found.values())
    ordered = [e.testid for e in doc.elements if e.testid.startswith("slot-2026")]
    assert ordered == [
        f"slot-2026-12-0{day}-{meal}" for day in (1, 2) for meal in ("breakfast", "lunch", "dinner")
    ]


@pytest.mark.parametrize(("days", "people"), [(1, 1), (14, 12)])
def test_boundaries_are_accepted(logged_in_client: TestClient, days: int, people: int) -> None:
    response = post_plan(logged_in_client, days=days, people=people)
    assert response.status_code == 200
    assert len(slots(page(response))) == days


@pytest.mark.parametrize(
    ("field", "value", "testid", "message"),
    [
        ("days", "0", "error-days", "Must be between 1 and 14"),
        ("days", "15", "error-days", "Must be between 1 and 14"),
        ("days", "abc", "error-days", "Must be between 1 and 14"),
        ("people", "0", "error-people", "Must be between 1 and 12"),
        ("people", "13", "error-people", "Must be between 1 and 12"),
        ("people", "many", "error-people", "Must be between 1 and 12"),
        ("start", "soon", "error-start", "Enter a valid date"),
    ],
)
def test_invalid_field_is_refused_and_values_are_kept(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    field: str,
    value: str,
    testid: str,
    message: str,
) -> None:
    data = {
        "start": "2026-12-03",
        "days": "4",
        "people": "5",
        "meals": ["lunch", "dinner"],
        "leftovers": "same_meal",
        "seed": "",
        field: value,
    }
    fake_mealie.requests.clear()
    response = logged_in_client.post("/plans", data=data)
    assert response.status_code == 422
    doc = page(response)
    assert doc.text(testid) == message
    assert _value(doc, field) == value
    assert _checked(doc, "meals") == ["lunch", "dinner"]
    assert _checked(doc, "leftovers") == ["same_meal"]
    assert fake_mealie.requests == []
    assert _rows(app, Plan) == []


def test_unknown_meals_only_is_refused(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/plans",
        data={"start": "2026-12-01", "days": "1", "people": "1", "meals": ["brunch"]},
    )
    assert response.status_code == 422
    assert page(response).text("error-meals") == "Choose at least one meal"


def test_next_day_lunch_without_lunch_is_refused(logged_in_client: TestClient) -> None:
    response = post_plan(logged_in_client, meals=["dinner"], leftovers="next_day_lunch")
    assert response.status_code == 422
    assert page(response).text("error-leftovers") == "Next day's lunch needs lunch selected"


def test_unknown_leftovers_is_refused(logged_in_client: TestClient) -> None:
    response = post_plan(logged_in_client, leftovers="sometimes")
    assert response.status_code == 422
    assert page(response).text("error-leftovers") == "Choose where leftovers go"


def test_explicit_seed_is_stored_unchanged(logged_in_client: TestClient, app: FastAPI) -> None:
    post_plan(logged_in_client, seed=4242)
    assert [plan.seed for plan in _rows(app, Plan)] == [4242]


def test_blank_seed_is_drawn_with_32_bits(
    logged_in_client: TestClient, app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[int] = []

    def fake_randbits(bits: int) -> int:
        asked.append(bits)
        return 123456

    monkeypatch.setattr("mealie_manager.services.planning.secrets.randbits", fake_randbits)
    logged_in_client.post(
        "/plans",
        data={"start": "2026-12-01", "days": "1", "people": "1", "meals": ["dinner"], "seed": ""},
    )
    assert asked == [32]
    assert [plan.seed for plan in _rows(app, Plan)] == [123456]


def test_post_refreshes_the_recipe_cache(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["2 leeks"])
    post_plan(logged_in_client)
    (row,) = _rows(app, RecipeCache)
    assert (row.name, row.ingredient_keys) == ("Soup", ["leeks"])


def test_not_connected_creates_no_plan(authed_client: TestClient, app: FastAPI) -> None:
    response = post_plan(authed_client)
    assert response.status_code == 200
    assert page(response).text("plan-status") == "Connect Mealie in Settings first"
    assert _rows(app, Plan) == []


def test_rejected_key_creates_no_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.api_key = "rotated"
    response = post_plan(logged_in_client, days=3)
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("plan-status") == "Mealie rejected the API key (401)"
    assert _value(doc, "days") == "3"
    assert _rows(app, Plan) == []


def test_unreachable_mealie_creates_no_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.base_url = "https://elsewhere.example.org"
    response = post_plan(logged_in_client)
    assert response.status_code == 200
    assert (
        page(response).text("plan-status") == "Could not reach Mealie at https://mealie.example.com"
    )
    assert _rows(app, Plan) == []


# -- GET /plans/{id} -----------------------------------------------------------------------


def test_unknown_plan_is_404(logged_in_client: TestClient) -> None:
    assert logged_in_client.get("/plans/999").status_code == 404


def _name(element: Any) -> str:
    """The recipe name: slot text before the servings line (T027)."""
    return re.split(r" (?:serves \d+|cooking for)", str(element.text))[0]


def test_plan_page_shows_recipe_slots_and_empty_slots(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    ids = {fake_mealie.add_recipe(name, [name.lower()]).id for name in ("Soup", "Stew")}
    doc = page(post_plan(logged_in_client, days=3, seed=1))
    found = list(slots(doc).values())
    cooked = [e for e in found if e.get("data-kind") == "recipe"]
    empty = [e for e in found if e.get("data-kind") == "empty"]
    assert len(cooked) == 2
    assert {e.get("data-recipe-id") for e in cooked} == ids
    assert {_name(e) for e in cooked} == {"Soup", "Stew"}
    assert [e.text for e in empty] == [NO_RECIPE]
    assert all("data-recipe-id" not in e.attrs for e in empty)
    stored = {(row.kind, row.mealie_recipe_id, row.recipe_name) for row in _rows(app, PlanSlot)}
    assert ("empty", None, None) in stored
    assert {row[2] for row in stored if row[0] == "recipe"} == {"Soup", "Stew"}


def _planned_names(response: Any) -> set[str]:
    return {_name(e) for e in slots(page(response)).values() if e.get("data-kind") == "recipe"}


def test_changed_staples_change_the_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Plain", ["rice", "leek"])
    fake_mealie.add_recipe("Plus", ["rice", "leek", "kale"])
    fake_mealie.add_recipe("Odd1", ["w1", "w2", "w3"])
    fake_mealie.add_recipe("Odd2", ["w1", "w2", "w3"])
    assert _planned_names(post_plan(logged_in_client, days=2, seed=1)) == {"Odd1", "Odd2"}
    with app.state.session_factory() as session:
        row = session.get(AppSettings, 1)
        assert row is not None
        row.staples = ["w1", "W2 ", "w3"]
        session.commit()
    assert _planned_names(post_plan(logged_in_client, days=2, seed=1)) == {"Plain", "Plus"}


def _set_window(app: FastAPI, days: int) -> None:
    with app.state.session_factory() as session:
        row = session.get(AppSettings, 1)
        assert row is not None
        row.no_repeat_days = days
        session.commit()


def _mealplan_requests(fake: FakeMealie) -> list[Any]:
    return [r for r in fake.requests if r.url.path == "/api/households/mealplans"]


@pytest.mark.parametrize("days", [0, 1])
def test_no_history_request_when_the_window_is_empty(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, days: int
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    _set_window(app, days)
    post_plan(logged_in_client, start="2026-12-15")
    assert _mealplan_requests(fake_mealie) == []


def test_history_is_read_once_for_the_window_before_the_start(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    _set_window(app, 14)
    post_plan(logged_in_client, start="2026-12-15")
    (request,) = _mealplan_requests(fake_mealie)
    assert request.url.params["start_date"] == "2026-12-02"
    assert request.url.params["end_date"] == "2026-12-14"


def test_boundary_recipe_cooked_fourteen_days_before_is_allowed_and_thirteen_is_not(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    _set_window(app, 14)
    fake_mealie.add_mealplan(dt.date(2026, 12, 1), recipe=soup)
    first = slots(page(post_plan(logged_in_client, start="2026-12-15", days=2))).values()
    assert [e.get("data-kind") for e in first] == ["recipe", "empty"]
    fake_mealie.mealplans.clear()
    fake_mealie.add_mealplan(dt.date(2026, 12, 2), recipe=soup)
    second = slots(page(post_plan(logged_in_client, start="2026-12-15", days=2))).values()
    assert [e.get("data-kind") for e in second] == ["empty", "recipe"]


def test_history_failure_rerenders_the_form_and_creates_no_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    original = fake_mealie.handle

    def failing(request: Any) -> Any:
        if request.url.path == "/api/households/mealplans":
            raise httpx.ConnectError("down", request=request)
        return original(request)

    fake_mealie.transport = httpx.MockTransport(failing)
    app.state.mealie_transport = fake_mealie.transport
    response = post_plan(logged_in_client, start="2026-12-15")
    assert response.status_code == 200
    assert (
        page(response).text("plan-status") == "Could not reach Mealie at https://mealie.example.com"
    )
    assert _rows(app, Plan) == []


def test_changed_staples_through_the_settings_route_change_the_plan(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Plain", ["rice", "leek"])
    fake_mealie.add_recipe("Plus", ["rice", "leek", "kale"])
    fake_mealie.add_recipe("Odd1", ["w1", "w2", "w3"])
    fake_mealie.add_recipe("Odd2", ["w1", "w2", "w3"])
    assert _planned_names(post_plan(logged_in_client, days=2, seed=1)) == {"Odd1", "Odd2"}
    saved = logged_in_client.post(
        "/settings/planning",
        data={"no_repeat_days": "14", "suggestion_count": "3", "staples": "W1\n w2 \nw1\nw3"},
    )
    assert saved.status_code == 200
    assert _planned_names(post_plan(logged_in_client, days=2, seed=1)) == {"Plain", "Plus"}


def test_plan_page_heading_names_range_and_people(logged_in_client: TestClient) -> None:
    doc = page(post_plan(logged_in_client, days=3, people=4))
    assert doc.text("plan-heading") == "2026-12-01 to 2026-12-03, 4 people"


_BUDGET = "mealie_manager.services.planning.MAX_NODES"


def _four_recipes(fake: FakeMealie) -> None:
    fake.add_recipe("A", ["chicken", "peppers", "rice", "soy sauce"])
    fake.add_recipe("B", ["chicken", "peppers", "tortillas", "onion"])
    fake.add_recipe("C", ["beef mince", "pasta sheets", "tomato", "cheese"])
    fake.add_recipe("D", ["rice", "peppers", "egg", "soy sauce"])


def _assert_no_notice(response: Any) -> None:
    assert "Approximate plan" not in response.text
    assert not page(response).has("plan-approximate")


def test_cut_short_plan_stores_the_flag_and_shows_no_notice(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _four_recipes(fake_mealie)
    monkeypatch.setattr(_BUDGET, 1)
    response = post_plan(logged_in_client, days=3)
    _assert_no_notice(response)
    _assert_no_notice(logged_in_client.get(f"/plans/{plan_id(response)}"))
    assert [row.exhaustive for row in _rows(app, Plan)] == [False]


def test_exhaustive_plan_stores_the_flag_and_shows_no_notice(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    response = post_plan(logged_in_client, days=1)
    _assert_no_notice(response)
    _assert_no_notice(logged_in_client.get(f"/plans/{plan_id(response)}"))
    assert [row.exhaustive for row in _rows(app, Plan)] == [True]


def test_regenerate_reevaluates_the_flag(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _four_recipes(fake_mealie)
    with monkeypatch.context() as patch:
        patch.setattr(_BUDGET, 1)
        pid = plan_id(post_plan(logged_in_client, days=3))
    assert [row.exhaustive for row in _rows(app, Plan)] == [False]
    _assert_no_notice(logged_in_client.post(f"/plans/{pid}/regenerate"))
    _assert_no_notice(logged_in_client.get(f"/plans/{pid}"))
    assert [row.exhaustive for row in _rows(app, Plan)] == [True]
    monkeypatch.setattr(_BUDGET, 1)
    _assert_no_notice(logged_in_client.post(f"/plans/{pid}/regenerate"))
    _assert_no_notice(logged_in_client.get(f"/plans/{pid}"))
    assert [row.exhaustive for row in _rows(app, Plan)] == [False]


# -- Restyle (T029): structure, ids and static copy ------------------------------------------

_HX = {"HX-Request": "true"}


def test_plan_form_keeps_ids_names_and_test_ids(logged_in_client: TestClient) -> None:
    doc = page(logged_in_client.get("/"))
    ids = {e.attrs.get("id") for e in doc.elements}
    assert {"plan-start", "plan-days", "plan-people"} <= ids
    for meal in ("breakfast", "lunch", "dinner"):
        assert f"plan-meal-{meal}" in ids
    for value in ("none", "same_meal", "next_day_lunch"):
        assert f"plan-leftovers-{value}" in ids
    assert [doc.named("input", n)[0].attrs["id"] for n in ("start", "days", "people")] == [
        "plan-start",
        "plan-days",
        "plan-people",
    ]
    form = doc.one("plan-form")
    assert form.attrs["hx-get"] == "/"
    assert form.attrs["hx-trigger"] == "change[target.name != 'description']"
    assert form.attrs["hx-target"] == "#plan-form"
    assert form.attrs["hx-swap"] == "outerHTML"


def test_static_panel_is_on_the_page_but_not_in_the_swapped_partial(
    logged_in_client: TestClient,
) -> None:
    full = logged_in_client.get("/")
    partial = logged_in_client.get("/", headers=_HX)
    for text in (
        "How plans are made",
        "Fewest distinct ingredients to buy. Salt, pepper and oils don&#39;t count.",
        "Web recipes are suggested, never invented. You approve each one.",
        "Change planning settings",
    ):
        assert text.replace("&#39;", "'") in full.text.replace("&#39;", "'")
        assert text.replace("&#39;", "'") not in partial.text.replace("&#39;", "'")
    assert 'href="/settings"' in full.text


def test_swapped_partial_disables_next_day_lunch_only_without_lunch(
    logged_in_client: TestClient,
) -> None:
    dinner = page(logged_in_client.get("/", params={"meals": "dinner"}, headers=_HX))
    assert "disabled" in _radio(dinner, "next_day_lunch").attrs
    lunch = page(logged_in_client.get("/", params={"meals": "lunch"}, headers=_HX))
    assert "disabled" not in _radio(lunch, "next_day_lunch").attrs


def test_invalid_submit_marks_the_control_invalid(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-03",
            "days": "99",
            "people": "2",
            "meals": ["dinner"],
            "leftovers": "none",
            "seed": "",
        },
    )
    doc = page(response)
    assert doc.named("input", "days")[0].attrs.get("aria-invalid") == "true"
    assert doc.named("input", "people")[0].attrs.get("aria-invalid") is None
    assert doc.has("error-days")


# -- Plan page restyle (T028) ----------------------------------------------------------------


def test_leftover_slot_says_where_it_comes_from(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    response = post_plan(
        logged_in_client,
        start="2026-11-30",
        days=2,
        meals=["lunch", "dinner"],
        leftovers="next_day_lunch",
    )
    found = slots(page(response))
    leftover = found[(dt.date(2026, 12, 1), "lunch")]
    assert leftover.get("data-kind") == "leftover"
    (source,) = [
        key
        for key, element in found.items()
        if element.get("data-kind") == "recipe" and "Monday stew" in str(element.text)
    ]
    expected = f"from {source[0].strftime('%a')} {source[1]}"
    assert str(leftover.text) == "Leftovers: Monday stew"
    assert response.text.count(expected) == 1
    assert response.text.count("slot-from") == 1


def test_ticks_survive_a_422_and_the_htmx_rerender(logged_in_client: TestClient) -> None:
    ticked = ["lower_calorie", "higher_protein"]
    refused = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "99",
            "people": "2",
            "meals": ["dinner"],
            "preferences": ticked,
        },
    )
    partial = logged_in_client.get(
        "/", params={"meals": "dinner", "preferences": ticked}, headers=_HX
    )

    assert refused.status_code == 422
    assert _checked(page(refused), "preferences") == ticked
    assert _checked(page(partial), "preferences") == ticked


def test_ticks_survive_a_mealie_error(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.api_key = "rotated"
    response = logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "1",
            "people": "2",
            "meals": ["dinner"],
            "preferences": ["higher_protein"],
        },
    )

    assert _checked(page(response), "preferences") == ["higher_protein"]


@pytest.mark.parametrize("linked", [False, True])
def test_lower_cost_is_dropped_without_a_provider_with_a_model(
    logged_in_client: TestClient, app: FastAPI, linked: bool
) -> None:
    if linked:
        link_with_model(logged_in_client, "anthropic", None)

    logged_in_client.post(
        "/plans",
        data={
            "start": "2026-12-01",
            "days": "1",
            "people": "2",
            "meals": ["dinner"],
            "preferences": ["lower_cost", "unknown", "higher_protein", "higher_protein"],
        },
    )

    assert [plan.preferences for plan in _rows(app, Plan)] == [["higher_protein"]]


def test_a_stored_lower_cost_survives_regenerate_without_the_provider(
    logged_in_client: TestClient, app: FastAPI
) -> None:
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
    logged_in_client.post("/settings/providers/anthropic/delete")

    again = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate", headers={})

    assert page(again).text("plan-preferences") == "Lower cost"
    assert [plan.preferences for plan in _rows(app, Plan)] == [["lower_cost"]]


def test_page_and_swapped_partial_keep_the_same_test_ids(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    pid = plan_id(post_plan(logged_in_client, days=2))
    full = page(logged_in_client.get(f"/plans/{pid}"))
    href = next(
        str(e.attrs["hx-get"])
        for e in full.elements
        if str(e.attrs.get("hx-get")).endswith("/options")
    )
    partial_response = logged_in_client.get(href, headers=_HX)
    assert partial_response.text.lstrip().startswith('<section id="plan-grid"')
    partial = page(partial_response)
    for doc in (full, partial):
        assert doc.has("plan-summary")
        assert doc.has("plan-grid")
        assert doc.has("regenerate")
        for day in ("2026-12-01", "2026-12-02"):
            assert doc.has(f"swap-{day}-dinner")
    assert full.has("clear-2026-12-01-dinner") or full.has("clear-2026-12-02-dinner")
