"""The HTMX Make plan run and its overlay routes (PRD 005 N1, ADR-015).

Jobs are held by replacing the launcher and are run in the test thread.
"""

import datetime as dt
import logging
import re
from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from mealie_manager.db.models import AppSettings, Plan, PlanSlot, Suggestion
from mealie_manager.services.plan_run import RunKind
from tests.acceptance.helpers import (
    Page,
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    set_password,
    set_planning,
)
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

HX = {"HX-Request": "true"}
FORM = {
    "start": "2026-12-01",
    "days": "1",
    "people": "2",
    "meals": ["dinner"],
    "leftovers": "none",
    "seed": "1",
}
URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
STEPS = ("read", "sort", "build", "search", "check")
WORDS = {
    "waiting": "Waiting",
    "running": "Running",
    "done": "Done",
    "skipped": "Skipped",
    "warning": "Warning",
    "failed": "Failed",
}

type Jobs = list[Callable[[], None]]


@pytest.fixture
def jobs(app: FastAPI) -> Jobs:
    held: Jobs = []
    app.state.run_launcher = held.append
    return held


@pytest.fixture
def library(fake_mealie: FakeMealie, fake_finder: FakeUrlFinder) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Web chicken", ["chicken", "rice"])
    fake_finder.urls = [URL]


def _start(client: TestClient) -> tuple[Page, str]:
    doc = page(client.post("/plans", data=FORM, headers=HX))
    (url,) = [
        str(e.attrs["hx-get"])
        for e in doc.elements
        if str(e.attrs.get("hx-get")).startswith("/runs/")
    ]
    return doc, url


def _states(doc: Page) -> dict[str, str]:
    return {name: doc.one(f"run-step-{name}").get("data-state") for name in STEPS}


def _assert_words(doc: Page) -> None:
    for name, state in _states(doc).items():
        assert WORDS[state] in doc.text(f"run-step-{name}")


def _plans(app: FastAPI) -> list[Plan]:
    with app.state.session_factory() as session:
        return list(session.scalars(select(Plan)).all())


def _finished_overlay(client: TestClient, app: FastAPI, jobs: Jobs) -> Page:
    """Run the job and render its last state, which a finished run's URL no longer shows."""
    _, url = _start(client)
    jobs.pop()()
    run = app.state.runs.get(url.rsplit("/", 1)[-1])
    template = app.state.templates.get_template("partials/run_overlay.html")
    return Page(template.render(run=run))


def test_the_started_overlay_is_a_modal_dialog_with_no_close_control(
    logged_in_client: TestClient, jobs: Jobs, library: None
) -> None:
    doc, url = _start(logged_in_client)
    overlay = doc.one("run-overlay")
    assert overlay.get("role") == "dialog"
    assert overlay.get("aria-modal") == "true"
    assert not doc.has("run-back")
    assert [e.tag for e in doc.elements if e.tag in ("button", "a")] == []
    _assert_words(doc)
    assert len(jobs) == 1
    jobs.pop()()
    assert logged_in_client.get(url, headers=HX).headers["HX-Redirect"] == "/plans/1"


def test_the_htmx_make_plan_stores_the_ticked_preferences(
    logged_in_client: TestClient, app: FastAPI, jobs: Jobs, library: None
) -> None:
    data = {**FORM, "preferences": ["higher_protein", "lower_calorie"]}
    logged_in_client.post("/plans", data=data, headers=HX)
    jobs.pop()()
    assert [plan.preferences for plan in _plans(app)] == [["lower_calorie", "higher_protein"]]


def test_an_invalid_form_swaps_the_form_back_and_starts_nothing(
    logged_in_client: TestClient, jobs: Jobs
) -> None:
    data = {**FORM, "days": "20", "meals": []}
    response = logged_in_client.post("/plans", data=data, headers=HX)
    assert response.status_code == 422
    assert response.headers["HX-Retarget"] == "#plan-form"
    assert response.headers["HX-Reswap"] == "outerHTML"
    assert response.text.lstrip().startswith('<section id="plan-form">')
    doc = page(response)
    assert doc.text("error-days") == "Must be between 1 and 14"
    assert doc.text("error-meals") == "Choose at least one meal"
    assert jobs == []


def test_a_second_start_returns_the_active_run(
    logged_in_client: TestClient, jobs: Jobs, library: None
) -> None:
    _, first = _start(logged_in_client)
    _, second = _start(logged_in_client)
    assert first == second
    assert len(jobs) == 1
    jobs.pop()()


def test_a_target_of_zero_skips_the_search_and_the_check(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
    fake_finder: FakeUrlFinder,
) -> None:
    link_provider(logged_in_client)
    set_planning(logged_in_client, suggestion_count=0)
    doc = _finished_overlay(logged_in_client, app, jobs)
    assert _states(doc) == {
        "read": "done",
        "sort": "done",
        "build": "done",
        "search": "skipped",
        "check": "skipped",
    }
    assert not doc.has("run-found")
    _assert_words(doc)
    assert fake_finder.calls == []


def test_a_rejected_key_at_the_search_is_a_warning_and_skips_the_check(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
    fake_finder: FakeUrlFinder,
) -> None:
    link_provider(logged_in_client)
    fake_finder.rejected_keys = {"sk-test-1234"}
    fake_finder.urls = []
    doc = _finished_overlay(logged_in_client, app, jobs)
    states = _states(doc)
    assert states["search"] == "warning"
    assert states["check"] == "skipped"
    assert "Anthropic rejected the API key" in doc.text("run-step-search")
    _assert_words(doc)


def test_a_mealie_error_while_building_fails_that_step_and_stores_no_plan(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
    fake_mealie: FakeMealie,
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/households/mealplans":
            return httpx.Response(401)
        response: httpx.Response = fake_mealie.handle(request)
        return response

    app.state.mealie_transport = httpx.MockTransport(handle)
    _, url = _start(logged_in_client)
    jobs.pop()()
    doc = page(logged_in_client.get(url, headers=HX))
    assert _states(doc)["read"] == "done"
    assert _states(doc)["build"] == "failed"
    assert "Mealie rejected the API key (401)" in doc.text("run-step-build")
    assert doc.text("run-back") == "Back to the form"
    _assert_words(doc)
    assert _plans(app) == []


def test_an_unexpected_error_fails_the_run_and_logs_its_type_only(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("secret text")

    monkeypatch.setattr("mealie_manager.services.planning.plan_meals", explode)
    _, url = _start(logged_in_client)
    with caplog.at_level(logging.ERROR):
        jobs.pop()()
    doc = page(logged_in_client.get(url, headers=HX))
    assert _states(doc)["build"] == "failed"
    assert "Something went wrong" in doc.text("run-step-build")
    assert "error=RuntimeError" in caplog.text
    assert "secret text" not in caplog.text
    assert "Traceback" not in caplog.text
    assert _plans(app) == []


def _stored(app: FastAPI) -> tuple[object, ...]:
    """Everything a Regenerate may change: seed, message, slot rows and suggestion rows."""
    with app.state.session_factory() as session:
        plan = session.scalars(select(Plan)).one()
        slots = session.scalars(select(PlanSlot).order_by(PlanSlot.id)).all()
        suggestions = session.scalars(select(Suggestion).order_by(Suggestion.id)).all()
        return (
            plan.seed,
            plan.discovery_status,
            [(s.id, s.date, s.meal, s.kind, s.mealie_recipe_id) for s in slots],
            [(s.id, s.url, s.status, s.target_slot_id) for s in suggestions],
        )


def _run_url(doc: Page) -> str:
    return str(doc.one("run-overlay").get("hx-get"))


def test_htmx_regenerate_waits_for_the_job_and_honours_the_seed(
    logged_in_client: TestClient, app: FastAPI, jobs: Jobs, library: None
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=1))
    before = _stored(app)
    response = logged_in_client.post(
        f"/plans/{pid}/regenerate", data={"seed": "424242"}, headers=HX
    )
    assert response.status_code == 200
    doc = page(response)
    assert "Regenerating your plan" in response.text
    assert not doc.has("run-step-read")
    assert doc.one("run-step-sort").get("data-state") == "skipped"
    assert len(jobs) == 1
    assert _stored(app) == before
    jobs.pop()()
    assert _plans(app)[0].seed == 424242
    finished = logged_in_client.get(_run_url(doc), headers=HX)
    assert finished.headers["HX-Redirect"] == f"/plans/{pid}"


def test_htmx_regenerate_ignores_a_bad_seed(
    logged_in_client: TestClient, app: FastAPI, jobs: Jobs, library: None
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=1, seed=1))
    logged_in_client.post(f"/plans/{pid}/regenerate", data={"seed": "banana"}, headers=HX)
    jobs.pop()()
    assert _plans(app)[0].seed != 1


def test_htmx_regenerate_of_an_unknown_plan_starts_nothing(
    logged_in_client: TestClient, jobs: Jobs, library: None
) -> None:
    response = logged_in_client.post("/plans/9999/regenerate", headers=HX)
    assert response.status_code == 404
    assert jobs == []
    doc, _ = _start(logged_in_client)
    assert "Making your plan" in doc.html
    assert len(jobs) == 1
    jobs.pop()()


@pytest.mark.parametrize("how", ["mealie-error", "not-connected"])
def test_a_failed_regenerate_offers_close_and_changes_nothing(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
    fake_mealie: FakeMealie,
    how: str,
) -> None:
    link_provider(logged_in_client)
    pid = plan_id(post_plan(logged_in_client, days=1))
    with app.state.session_factory() as session:
        session.execute(update(Plan).values(discovery_status="Found 1 of 3 web recipes"))
        session.commit()
    before = _stored(app)
    assert before[3]  # there is a suggestion to keep

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/households/mealplans":
            return httpx.Response(401)
        response: httpx.Response = fake_mealie.handle(request)
        return response

    if how == "mealie-error":
        app.state.mealie_transport = httpx.MockTransport(handle)
        message = "Mealie rejected the API key (401)"
    else:
        with app.state.session_factory() as session:
            session.execute(
                update(AppSettings).values(mealie_base_url=None, mealie_api_key_enc=None)
            )
            session.commit()
        message = "Connect Mealie in Settings first"

    url = _run_url(page(logged_in_client.post(f"/plans/{pid}/regenerate", headers=HX)))
    jobs.pop()()
    doc = page(logged_in_client.get(url, headers=HX))
    assert doc.one("run-step-build").get("data-state") == "failed"
    assert message in doc.text("run-step-build")
    assert doc.text("run-back") == "Close"
    assert _stored(app) == before


def test_the_regenerate_form_targets_an_overlay_outside_the_grid(
    logged_in_client: TestClient, library: None
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=1))
    response = logged_in_client.get(f"/plans/{pid}")
    form = page(response).one("regenerate")
    assert form.get("hx-target") == "#run-overlay"
    assert form.get("hx-swap") == "innerHTML"
    assert form.get("hx-disabled-elt") == "find button"
    assert response.text.count('id="run-overlay"') == 1
    grid_end = response.text.rindex("</section>")
    assert response.text.index('id="run-overlay"') > grid_end


def _listed(client: TestClient) -> list[str]:
    doc = page(client.get("/plans"))
    return [str(e.testid) for e in doc.matching(re.compile(r"^plan-list-item-\d+$"))]


def test_the_plan_list_is_newest_first_with_date_ranges(
    logged_in_client: TestClient, app: FastAPI, library: None
) -> None:
    empty = page(logged_in_client.get("/plans"))
    assert not empty.has("plan-list")
    assert "No plans yet" in empty.html
    assert _listed(logged_in_client) == []

    first = plan_id(post_plan(logged_in_client, days=1))
    second = plan_id(post_plan(logged_in_client, days=3))  # same created_at: FixedClock

    assert _listed(logged_in_client) == [f"plan-list-item-{second}", f"plan-list-item-{first}"]
    doc = page(logged_in_client.get("/plans"))
    start = _plans(app)[0].start_date
    assert doc.text(f"plan-list-item-{first}") == f"{start} to {start}"
    assert doc.text(f"plan-list-item-{second}") == f"{start} to {start + dt.timedelta(days=2)}"
    assert "No plans yet" not in doc.html


@pytest.mark.parametrize("ending", ["finish", "fail"])
def test_a_running_make_plan_is_hidden_until_it_ends(
    logged_in_client: TestClient, app: FastAPI, library: None, ending: str
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=1))
    run, _ = app.state.runs.start(RunKind.CREATE)
    app.state.runs.reporter(run.id).planned(pid)
    assert _listed(logged_in_client) == []
    if ending == "finish":
        app.state.runs.finish(run.id)
    else:
        app.state.runs.fail(run.id, "broken")
    assert _listed(logged_in_client) == [f"plan-list-item-{pid}"]


def test_a_plan_being_regenerated_stays_listed(
    logged_in_client: TestClient, jobs: Jobs, library: None
) -> None:
    pid = plan_id(post_plan(logged_in_client, days=1))
    logged_in_client.post(f"/plans/{pid}/regenerate", headers=HX)
    assert _listed(logged_in_client) == [f"plan-list-item-{pid}"]
    jobs.pop()()


@pytest.mark.parametrize(("method", "path"), [("GET", "/plans"), ("POST", "/plans/1/regenerate")])
def test_the_list_and_regenerate_require_a_session(app: FastAPI, method: str, path: str) -> None:
    set_password(TestClient(app))
    plain = TestClient(app).request(method, path, follow_redirects=False)
    assert plain.status_code == 303
    assert plain.headers["location"] == "/login"
    htmx = TestClient(app).request(method, path, headers=HX, follow_redirects=False)
    assert htmx.headers["HX-Redirect"] == "/login"


def test_an_unknown_run_goes_to_the_plan_list(logged_in_client: TestClient) -> None:
    response = logged_in_client.get("/runs/nope", headers=HX)
    assert response.status_code == 204
    assert response.headers["HX-Redirect"] == "/plans"


@pytest.mark.parametrize("path", ["/runs/abc", "/runs/abc/dismiss"])
def test_run_routes_require_a_session(app: FastAPI, path: str) -> None:
    set_password(TestClient(app))
    plain = TestClient(app).get(path, follow_redirects=False)
    assert plain.status_code == 303
    assert plain.headers["location"] == "/login"
    htmx = TestClient(app).get(path, headers=HX, follow_redirects=False)
    assert htmx.headers["HX-Redirect"] == "/login"


def test_the_discovery_message_shows_on_the_first_view_only(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
) -> None:
    link_provider(logged_in_client)
    _, url = _start(logged_in_client)
    jobs.pop()()
    plan_url = logged_in_client.get(url, headers=HX).headers["HX-Redirect"]
    assert _plans(app)[0].discovery_status == "Found 1 of 3 web recipes"
    first = page(logged_in_client.get(plan_url))
    assert first.text("discovery-status") == "Found 1 of 3 web recipes"
    assert not page(logged_in_client.get(plan_url)).has("discovery-status")


def test_find_more_leaves_no_message_stored(
    logged_in_client: TestClient,
    app: FastAPI,
    jobs: Jobs,
    library: None,
) -> None:
    link_provider(logged_in_client)
    _start(logged_in_client)
    jobs.pop()()
    response = logged_in_client.post("/plans/1/suggestions/find", headers=HX)
    assert page(response).text("discovery-status") == "No new recipes found"
    assert _plans(app)[0].discovery_status is None
