"""Plans made around meals already in Mealie, through the routes (PRD 014 N4, ADR-032)."""

import datetime as dt
import re
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import Plan, PlanSlot
from tests.acceptance.helpers import (
    Page,
    add_page,
    link_provider,
    page,
    plan_id,
    set_planning,
    slots,
    suggestions,
)
from tests.acceptance.preference_helpers import (
    LOWER_CALORIE,
    make_plan,
    plan_data,
    planned,
    swap_to,
    swap_url,
)
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie, FakeRecipe

HX = {"HX-Request": "true"}
DAY = dt.date(2026, 12, 29)
NEXT = DAY + dt.timedelta(days=1)
MEALPLANS = "/api/households/mealplans"
ONE = "Counting 1 meal already in Mealie: Chicken stir-fry"


def _library(fake_mealie: FakeMealie) -> FakeRecipe:
    """Only the counted stir-fry decides between the two lunch candidates."""
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce", "tomato"])
    fake_mealie.add_recipe("Lentil soup", ["lentils", "carrot", "onion"])
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_mealplan(DAY, recipe=stir_fry)
    return stir_fry


def _lunch(client: TestClient, **fields: Any) -> Any:
    values: dict[str, Any] = {"start": DAY.isoformat(), "meals": ["lunch"], "reuse_existing": True}
    return make_plan(client, **{**values, **fields})


def _stored(app: FastAPI) -> list[Plan]:
    with app.state.session_factory() as session:
        return list(session.scalars(select(Plan)).all())


def _slot_rows(app: FastAPI) -> list[tuple[int, str | None]]:
    with app.state.session_factory() as session:
        rows = session.scalars(select(PlanSlot).order_by(PlanSlot.id)).all()
        return [(row.id, row.mealie_recipe_id) for row in rows]


def _reads(fake_mealie: FakeMealie) -> list[tuple[str, str]]:
    """The date range of every meal-plan read so far."""
    return [
        (request.url.params["start_date"], request.url.params["end_date"])
        for request in fake_mealie.requests
        if request.method == "GET" and request.url.path == MEALPLANS
    ]


def _options(doc: Page) -> list[str]:
    """The recipe ids offered by the open swap chooser, in the order shown."""
    return [e.testid.removeprefix("option-") for e in doc.elements if e.testid[:7] == "option-"]


def _ticked(doc: Page) -> bool:
    (box,) = doc.named("input", "reuse_existing")
    return "checked" in box.attrs


@pytest.mark.parametrize(
    ("query", "ticked"),
    [("", True), ("?start=2026-12-29", False), ("?start=2026-12-29&reuse_existing=on", True)],
)
def test_the_box_is_ticked_on_a_fresh_form_and_then_follows_the_query(
    logged_in_client: TestClient, query: str, ticked: bool
) -> None:
    doc = page(logged_in_client.get(f"/{query}"))

    assert _ticked(doc) is ticked
    assert "Reuse ingredients from meals already in Mealie on these dates" in doc.html


@pytest.mark.parametrize("headers", [{}, HX], ids=["full-page", "htmx"])
@pytest.mark.parametrize("ticked", [True, False])
def test_a_rejected_form_keeps_the_box_as_sent(
    logged_in_client: TestClient, ticked: bool, headers: dict[str, str]
) -> None:
    data = plan_data(days=20, reuse_existing=ticked)

    response = logged_in_client.post("/plans", data=data, headers=headers)

    assert response.status_code == 422
    assert _ticked(page(response)) is ticked


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_counted_ingredients_drive_the_choice_and_are_named(
    logged_in_client: TestClient, fake_mealie: FakeMealie, seed: int
) -> None:
    _library(fake_mealie)

    response = _lunch(logged_in_client, seed=seed)

    assert planned(fake_mealie, response) == ["Chicken salad"]
    assert page(response).text("counted-meals") == ONE


def test_two_counted_meals_are_both_named(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    stir_fry = _library(fake_mealie)
    fake_mealie.add_mealplan(NEXT, recipe=stir_fry, entry_type="side")

    response = _lunch(logged_in_client, days=2)

    assert page(response).text("counted-meals") == (
        "Counting 2 meals already in Mealie: Chicken stir-fry, Chicken stir-fry"
    )


def test_there_is_no_line_when_unticked(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _library(fake_mealie)

    response = _lunch(logged_in_client, reuse_existing=False)

    assert not page(response).has("counted-meals")


def test_notes_planned_slots_and_other_dates_are_not_counted(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken"])
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    fake_mealie.add_mealplan(DAY, title="Leftovers: Beef lasagne")
    fake_mealie.add_mealplan(DAY, recipe=stir_fry, entry_type="lunch")
    fake_mealie.add_mealplan(NEXT, recipe=stir_fry)

    response = _lunch(logged_in_client)

    assert not page(response).has("counted-meals")


def test_a_counted_recipe_is_not_cooked_within_the_no_repeat_window(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    salad = fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    for index in range(5):
        fake_mealie.add_recipe(f"Other {index}", [f"thing {index}"])
    fake_mealie.add_mealplan(NEXT, recipe=salad)
    set_planning(logged_in_client, no_repeat_days=7)

    response = _lunch(logged_in_client, days=5)

    names = planned(fake_mealie, response)
    assert len(names) == 5
    assert "Chicken salad" not in names


def test_the_counted_meals_are_stored_and_only_regenerate_reads_them_again(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    stir_fry = _library(fake_mealie)
    made = _lunch(logged_in_client)
    pid = plan_id(made)
    first = {
        "date": DAY.isoformat(),
        "meal": "dinner",
        "recipe_id": stir_fry.id,
        "name": "Chicken stir-fry",
    }
    (plan,) = _stored(app)
    assert (plan.reuse_existing, plan.counted_meals) == (True, [first])
    fake_mealie.add_mealplan(DAY, recipe=stir_fry, entry_type="breakfast")
    reads = _reads(fake_mealie)

    shown = logged_in_client.get(f"/plans/{pid}")

    assert page(shown).text("counted-meals") == ONE
    assert _reads(fake_mealie) == reads
    for _ in range(2):  # the second run finds the meal plan unchanged
        regenerated = logged_in_client.post(f"/plans/{pid}/regenerate")

        assert page(regenerated).text("counted-meals") == (
            "Counting 2 meals already in Mealie: Chicken stir-fry, Chicken stir-fry"
        )
        (plan,) = _stored(app)
        assert plan.counted_meals == [{**first, "meal": "breakfast"}, first]


def test_an_unreadable_meal_plan_stores_no_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    _library(fake_mealie)
    set_planning(logged_in_client, no_repeat_days=0)
    fake_mealie.fail_request("GET", MEALPLANS)

    response = _lunch(logged_in_client)

    assert "500" in page(response).text("plan-status")
    assert slots(page(response)) == {}
    assert _stored(app) == []


def test_an_unreadable_meal_plan_fails_the_htmx_run(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    _library(fake_mealie)
    set_planning(logged_in_client, no_repeat_days=0)
    fake_mealie.fail_request("GET", MEALPLANS)
    jobs: list[Callable[[], None]] = []
    app.state.run_launcher = jobs.append

    started = logged_in_client.post("/plans", data=plan_data(reuse_existing=True), headers=HX)
    jobs.pop()()

    url = re.search(r'hx-get="(/runs/[^"]+)"', started.text)
    assert url is not None
    doc = page(logged_in_client.get(url.group(1), headers=HX))
    assert doc.one("run-step-build").get("data-state") == "failed"
    assert "500" in doc.text("run-step-build")
    assert _stored(app) == []


def test_regenerate_changes_nothing_when_the_meal_plan_cannot_be_read(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    _library(fake_mealie)
    set_planning(logged_in_client, no_repeat_days=0)
    pid = plan_id(_lunch(logged_in_client))
    (before,) = _stored(app)
    rows = _slot_rows(app)
    fake_mealie.fail_request("GET", MEALPLANS)

    response = logged_in_client.post(f"/plans/{pid}/regenerate")

    assert "500" in page(response).text("edit-status")
    (after,) = _stored(app)
    assert (after.seed, after.counted_meals) == (before.seed, before.counted_meals)
    assert _slot_rows(app) == rows


@pytest.mark.parametrize(
    ("no_repeat_days", "reuse", "expected"),
    [
        (0, False, []),
        (14, False, [("2026-12-16", "2026-12-28")]),
        (0, True, [("2026-12-29", "2026-12-31")]),
        (14, True, [("2026-12-16", "2026-12-28"), ("2026-12-29", "2026-12-31")]),
    ],
)
def test_only_a_ticked_box_reads_the_plan_dates(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    no_repeat_days: int,
    reuse: bool,
    expected: list[tuple[str, str]],
) -> None:
    _library(fake_mealie)
    set_planning(logged_in_client, no_repeat_days=no_repeat_days)

    _lunch(logged_in_client, days=3, reuse_existing=reuse)

    assert sorted(_reads(fake_mealie)) == expected


def test_saving_leaves_the_counted_entry_and_buys_only_the_planned_recipes(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    stir_fry = _library(fake_mealie)
    original = fake_mealie.mealplans[0]
    made = _lunch(logged_in_client)

    logged_in_client.post(f"/plans/{plan_id(made)}/save")

    assert original in fake_mealie.mealplans
    assert (original.date, original.entry_type, original.recipe_id) == (DAY, "dinner", stir_fry.id)
    added = [entry for entry in fake_mealie.mealplans if entry is not original]
    assert [entry.entry_type for entry in added] == ["lunch"]
    (shopping,) = fake_mealie.shopping_lists
    assert shopping.recipe_ids == [added[0].recipe_id]
    assert stir_fry.id not in shopping.recipe_ids


def test_a_counted_date_blocks_the_recipe_as_a_swap_until_no_repeat_is_off(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie
) -> None:
    salad = fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    for index in range(2):
        fake_mealie.add_recipe(f"Other {index}", [f"thing {index}"])
    fake_mealie.add_mealplan(NEXT, recipe=salad)
    set_planning(logged_in_client, no_repeat_days=7)
    made = _lunch(logged_in_client, days=2)
    url = swap_url(made, DAY.isoformat(), "lunch")
    rows = _slot_rows(app)

    offered = _options(page(logged_in_client.get(url)))
    swap_to(logged_in_client, made, salad, DAY.isoformat(), "lunch")

    assert salad.id not in offered
    assert _slot_rows(app) == rows
    set_planning(logged_in_client, no_repeat_days=0)
    assert salad.id in _options(page(logged_in_client.get(url)))


def test_swap_options_of_a_preference_plan_rank_by_reuse_with_counted_meals(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Apple pie", ["apples"])
    hash_ = fake_mealie.add_recipe("Yam hash", ["rice"])
    bake = fake_mealie.add_recipe("Zucchini bake", ["peppers"])
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["peppers", "rice"])
    fake_mealie.add_mealplan(DAY, recipe=stir_fry)
    made = _lunch(logged_in_client, preferences=[LOWER_CALORIE])
    (current,) = planned(fake_mealie, made)
    other = bake if current == hash_.name else hash_

    offered = _options(page(logged_in_client.get(swap_url(made, DAY.isoformat(), "lunch"))))

    assert offered[0] == other.id  # ahead of "Apple pie", which sorts first by name
    assert len(offered) == 2


def test_a_web_recipe_is_placed_and_highlighted_for_what_counted_meals_use(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Lentil soup", ["lentils", "carrot"])
    stir_fry = fake_mealie.add_recipe("Stir-fry", ["peppers", "rice"])
    fake_mealie.add_mealplan(DAY, recipe=stir_fry)
    url = "https://recipes.example.org/pepper-rice"
    add_page(fake_mealie, url, "Pepper rice", ["peppers", "rice"])
    fake_finder.urls = [url]
    link_provider(logged_in_client)
    set_planning(logged_in_client, no_repeat_days=7)

    made = _lunch(logged_in_client)
    reads = _reads(fake_mealie)
    shown = page(logged_in_client.get(f"/plans/{plan_id(made)}"))

    assert planned(fake_mealie, made) == ["Lentil soup"]
    (card,) = suggestions(shown)
    assert card.get("data-placement") == f"{DAY.isoformat()}-lunch"
    assert [e.text for e in shown.elements if "data-shared" in e.attrs] == ["peppers", "rice"]
    assert _reads(fake_mealie) == reads
