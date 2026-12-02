"""The HTMX Make plan run and its overlay routes (PRD 005 N1, ADR-015).

Jobs are held by replacing the launcher and are run in the test thread.
"""

import logging
from collections.abc import Callable

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import Plan
from tests.acceptance.helpers import (
    Page,
    add_page,
    link_provider,
    page,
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
