"""Change PRD 005, N1: Make plan shows its progress.

Contract for the delivering task (ADR-015):
- ``app.state.run_launcher`` is a callable that takes the run's job (a no-argument callable) and
  is read when a run starts. The tests replace it to hold the job, then call it themselves.
- ``POST /plans`` with ``HX-Request`` returns the ``run-overlay`` partial. While running, one
  element has ``hx-get="/runs/<id>"``; each step is ``run-step-<name>`` with ``data-state``.
- A finished run answers ``GET /runs/<id>`` with ``HX-Redirect: /plans/<plan id>``.
- Without a provider with a model, ``sort``, ``search`` and ``check`` already show as skipped
  while the plan is being built.

Progress is observed from inside the mocked calls, so no test waits or uses threads.
"""

import re
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from tests.acceptance.helpers import add_page, link_provider, page

STEPS = ("read", "sort", "build", "search", "check")
HX = {"HX-Request": "true"}
FORM = {
    "start": "2026-12-01",
    "days": "1",
    "people": "2",
    "meals": ["dinner"],
    "leftovers": "none",
    "seed": "1",
}
CLASSIFY_NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."
URLS = [f"https://www.seriouseats.com/dish-{name}" for name in ("one", "two", "three")]


def _hold(app: Any) -> list[Callable[[], None]]:
    jobs: list[Callable[[], None]] = []
    app.state.run_launcher = jobs.append
    return jobs


def _run_url(doc: Any) -> str:
    urls = {
        str(e.attrs["hx-get"])
        for e in doc.elements
        if re.fullmatch(r"/runs/[A-Za-z0-9_-]+", str(e.attrs.get("hx-get")))
    }
    assert len(urls) == 1, "the running overlay polls its run"
    return urls.pop()


def _states(doc: Any) -> dict[str, str]:
    return {
        name: doc.one(f"run-step-{name}").get("data-state")
        for name in STEPS
        if doc.has(f"run-step-{name}")
    }


def _watch(
    app: Any, client: Any, fake_mealie: Any, monkeypatch: Any, targets: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str]]:
    """Snapshot the overlay the first time each mocked call happens during the run."""
    seen: dict[str, Any] = {}
    run: dict[str, str] = {}

    def snap(label: str) -> None:
        if "url" in run and label not in seen:
            seen[label] = page(client.get(run["url"]))

    scrapes: list[None] = []

    def handle(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if request.method == "GET" and path == "/api/recipes":
            snap("read")
        elif path == "/api/households/mealplans":
            snap("build")
        elif path == "/api/recipes/test-scrape-url":
            scrapes.append(None)
            snap(f"check{len(scrapes)}")
        response: httpx.Response = fake_mealie.handle(request)
        return response

    app.state.mealie_transport = httpx.MockTransport(handle)

    def spy(label: str, original: Callable[..., Any]) -> Callable[..., Any]:
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            snap(label)
            return original(*args, **kwargs)

        return wrapped

    for label, (target, method) in targets.items():
        monkeypatch.setattr(target, method, spy(label, getattr(target, method)))
    return seen, run


def _library(fake_mealie: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    for index, url in enumerate(URLS):
        add_page(fake_mealie, url, f"Web dish {index}", ["chicken", "rice"])


def _finish(client: Any, jobs: list[Callable[[], None]], url: str) -> str:
    """Run the held job and return where the finished run sends the browser."""
    jobs.pop()()
    redirect = client.get(url, headers=HX).headers["HX-Redirect"]
    assert re.fullmatch(r"/plans/\d+", redirect)
    return str(redirect)


@pytest.mark.skip(reason="pending: F38 progress overlay")
def test_f38_the_five_steps_go_green_in_turn_and_the_plan_opens(
    app, logged_in_client, fake_mealie, fake_finder, fake_classifier, monkeypatch
):
    """PRD N1 example: a provider is linked and the target is 3 → the overlay lists the 5 steps,
    step 1 spins while Mealie is read, each later step goes green in turn, and the browser opens
    the new plan."""
    _library(fake_mealie)
    fake_finder.urls = list(URLS)
    link_provider(logged_in_client)
    jobs = _hold(app)
    seen, run = _watch(
        app,
        logged_in_client,
        fake_mealie,
        monkeypatch,
        {
            "sort": (fake_classifier, "classify_recipes"),
            "search": (fake_finder, "find_recipe_urls"),
        },
    )

    started = page(logged_in_client.post("/plans", data=FORM, headers=HX))
    assert started.has("run-overlay")
    assert list(_states(started)) == list(STEPS)
    assert not started.has("run-back")
    run["url"] = _run_url(started)
    plan_url = _finish(logged_in_client, jobs, run["url"])

    assert _states(seen["read"])["read"] == "running"
    assert _states(seen["sort"])["read"] == "done"
    assert _states(seen["sort"])["sort"] == "running"
    assert _states(seen["build"])["sort"] == "done"
    assert _states(seen["build"])["build"] == "running"
    assert _states(seen["search"])["build"] == "done"
    assert _states(seen["search"])["search"] == "running"
    assert _states(seen["check2"])["search"] == "done"
    assert _states(seen["check2"])["check"] == "running"
    assert seen["check2"].text("run-found") == "1 of 3 found"
    assert len(page(logged_in_client.get(plan_url)).all("suggestion-title")) == 3


@pytest.mark.skip(reason="pending: F38 progress overlay")
def test_f38_without_a_provider_the_ai_steps_are_skipped(
    app, logged_in_client, fake_mealie, monkeypatch
):
    """PRD N1 example: no AI provider is linked → steps 2, 4 and 5 show as skipped, steps 1 and 3
    go green, and the plan opens."""
    _library(fake_mealie)
    jobs = _hold(app)
    seen, run = _watch(app, logged_in_client, fake_mealie, monkeypatch, {})

    run["url"] = _run_url(page(logged_in_client.post("/plans", data=FORM, headers=HX)))
    plan_url = _finish(logged_in_client, jobs, run["url"])

    assert _states(seen["build"]) == {
        "read": "done",
        "sort": "skipped",
        "build": "running",
        "search": "skipped",
        "check": "skipped",
    }
    assert logged_in_client.get(plan_url).status_code == 200


@pytest.mark.skip(reason="pending: F38 progress overlay")
def test_f38_a_classification_failure_is_a_warning_and_the_run_carries_on(
    app, logged_in_client, fake_mealie, fake_finder, fake_classifier, monkeypatch
):
    """PRD N1 example: the provider fails at step 2 → step 2 turns amber with the message, steps
    3 to 5 still run, and the plan opens with the same notice."""
    _library(fake_mealie)
    fake_finder.urls = list(URLS)
    fake_classifier.fail = True
    link_provider(logged_in_client)
    jobs = _hold(app)
    seen, run = _watch(
        app,
        logged_in_client,
        fake_mealie,
        monkeypatch,
        {"search": (fake_finder, "find_recipe_urls")},
    )

    run["url"] = _run_url(page(logged_in_client.post("/plans", data=FORM, headers=HX)))
    plan_url = _finish(logged_in_client, jobs, run["url"])

    during = seen["search"]
    assert _states(during)["sort"] == "warning"
    assert CLASSIFY_NOTICE in during.text("run-step-sort")
    assert _states(during)["build"] == "done"
    assert "check1" in seen
    assert page(logged_in_client.get(plan_url)).text("classify-notice") == CLASSIFY_NOTICE


@pytest.mark.skip(reason="pending: F38 progress overlay")
def test_f38_a_rejected_mealie_key_fails_step_one_and_stores_no_plan(
    app, logged_in_client, fake_mealie
):
    """PRD N1 example: Mealie rejects the key at step 1 → step 1 turns red with today's error, no
    later step runs, no plan is stored, and Back to the form returns to the form."""
    _library(fake_mealie)
    fake_mealie.api_key = "rotated-key"
    jobs = _hold(app)

    url = _run_url(page(logged_in_client.post("/plans", data=FORM, headers=HX)))
    jobs.pop()()
    response = logged_in_client.get(url, headers=HX)

    doc = page(response)
    assert "HX-Redirect" not in response.headers
    assert _states(doc)["read"] == "failed"
    assert "Mealie rejected the API key (401)" in doc.text("run-step-read")
    assert all(_states(doc)[name] in ("waiting", "skipped") for name in STEPS[1:])
    assert doc.has("run-back")
    assert all(e.attrs.get("hx-get") != url for e in doc.elements)
    dismissed = logged_in_client.get(f"{url}/dismiss", headers=HX)
    assert dismissed.status_code == 200
    assert dismissed.text.strip() == ""
    assert logged_in_client.get("/plans/1").status_code == 404


@pytest.mark.skip(reason="pending: F38 progress overlay")
def test_f38_without_javascript_make_plan_works_as_before(app, logged_in_client, fake_mealie):
    """PRD N1: without JavaScript, Make plan works as today: one request, then the plan page."""
    _library(fake_mealie)
    jobs = _hold(app)

    response = logged_in_client.post("/plans", data=FORM, follow_redirects=False)

    assert response.status_code == 303
    assert re.fullmatch(r"/plans/\d+", response.headers["location"])
    assert jobs == []
