"""Change PRD 005, N1: Regenerate shows the overlay, and a run finishes with the page closed.

Same contract as ``test_f38_progress_overlay.py``. ``GET /plans`` lists the stored plans as
``plan-list-item-<id>``, and the web-search message is stored with the plan (ADR-015).
"""

import re
from collections.abc import Callable
from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, plan_id, post_plan

HX = {"HX-Request": "true"}
URL = "https://www.seriouseats.com/dish-one"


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
    assert len(urls) == 1
    return urls.pop()


@pytest.mark.skip(reason="pending: F39 regenerate overlay and plan list")
def test_f39_regenerate_shows_the_overlay_without_step_one(app, logged_in_client, fake_mealie):
    """PRD N1: Regenerate shows the same overlay without step 1, and step 2 is skipped."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    pid = plan_id(post_plan(logged_in_client, days=1))
    jobs = _hold(app)

    started = page(logged_in_client.post(f"/plans/{pid}/regenerate", headers=HX))
    url = _run_url(started)

    assert started.has("run-overlay")
    assert not started.has("run-step-read")
    assert started.one("run-step-sort").get("data-state") == "skipped"
    for name in ("build", "search", "check"):
        assert started.has(f"run-step-{name}")
    jobs.pop()()
    assert logged_in_client.get(url, headers=HX).headers["HX-Redirect"] == f"/plans/{pid}"


@pytest.mark.skip(reason="pending: F39 regenerate overlay and plan list")
def test_f39_a_closed_page_still_gets_the_plan_in_the_list(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD N1: if the user closes or reloads the page, the work carries on, and the plan appears
    in the plan list when it's done. Its web-search message is shown on first view."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Web dish", ["chicken", "rice"])
    fake_finder.urls = [URL]
    link_provider(logged_in_client)
    jobs = _hold(app)
    form = {"start": "2026-12-01", "days": "1", "people": "2", "meals": ["dinner"], "seed": "1"}

    logged_in_client.post("/plans", data={**form, "leftovers": "none"}, headers=HX)
    before = page(logged_in_client.get("/plans"))
    jobs.pop()()
    after = page(logged_in_client.get("/plans"))

    listed = re.compile(r"^plan-list-item-(\d+)$")
    assert before.matching(listed) == []
    (item,) = after.matching(listed)
    pid = item.testid.rsplit("-", 1)[-1]
    assert "2026-12-01" in item.text
    assert f'href="/plans/{pid}"' in after.html
    first = page(logged_in_client.get(f"/plans/{pid}"))
    assert first.text("discovery-status") == "Found 1 of 3 web recipes"
    assert "Found 1 of 3 web recipes" not in logged_in_client.get(f"/plans/{pid}").text
    assert page(logged_in_client.get("/")).has("plans-link")
