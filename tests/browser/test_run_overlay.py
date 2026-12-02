"""Make plan's HTMX attributes in a real browser: validation, field edits and Enter (ADR-015)."""

import re

import pytest
from fastapi import FastAPI
from playwright.sync_api import Page, Request, expect

from mealie_manager.services.progress import RunStep
from tests.browser.conftest import setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie


def _connect_and_open_form(page: Page, live_server: LiveServer, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Chili", ["beans", "rice"], servings=4)
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    page.fill("#mealie-base-url", fake_mealie.base_url)
    page.fill("#mealie-api-key", fake_mealie.api_key)
    page.locator(tid("mealie-form")).get_by_role("button", name="Save", exact=True).click()
    expect(page.locator(tid("mealie-status"))).to_contain_text("Connected")
    page.goto(live_server.url + "/")


def _record_posts(page: Page) -> list[Request]:
    posts: list[Request] = []

    def keep(request: Request) -> None:
        if request.method == "POST" and request.url.endswith("/plans"):
            posts.append(request)

    page.on("request", keep)
    return posts


@pytest.mark.parametrize("how", ["click", "enter"])
def test_editing_a_field_then_starting_makes_one_run_over_htmx(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, how: str
) -> None:
    _connect_and_open_form(page, live_server, fake_mealie)
    posts = _record_posts(page)
    days = page.locator("#plan-days")
    days.click()
    page.keyboard.press("ControlOrMeta+A")
    page.keyboard.type("2")
    if how == "click":
        page.get_by_role("button", name="Make plan").click()
    else:
        page.keyboard.press("Enter")
    expect(page).to_have_url(re.compile(r"/plans/\d+$"))
    expect(page.locator(tid("plan-grid"))).to_be_visible()
    assert [post.headers.get("hx-request") for post in posts] == ["true"]
    assert "days=2" in (posts[0].post_data or "")


def test_a_failed_run_offers_the_way_back_to_the_form(
    page: Page,
    app: FastAPI,
    live_server: LiveServer,
    fake_mealie: FakeMealie,
) -> None:
    held: list[object] = []
    app.state.run_launcher = held.append
    _connect_and_open_form(page, live_server, fake_mealie)
    fake_mealie.api_key = "rotated-key"
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("run-overlay"))).to_be_visible()
    job = held[0]
    assert callable(job)
    job()
    expect(page.locator(tid("run-step-read"))).to_have_attribute("data-state", "failed")
    page.screenshot(path="test-results/run-overlay-failed.png")
    page.locator(tid("run-back")).click()
    expect(page.locator(tid("run-overlay"))).to_have_count(0)
    expect(page.get_by_role("button", name="Make plan")).to_be_enabled()


def test_an_out_of_range_field_starts_no_run(
    page: Page, app: FastAPI, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    _connect_and_open_form(page, live_server, fake_mealie)
    posts = _record_posts(page)
    # Set without a change event, which would re-render the form with the default.
    page.evaluate("document.querySelector('#plan-days').value = '20'")
    page.evaluate(
        "document.body.addEventListener('htmx:validation:halted', "
        "() => document.body.setAttribute('data-halted', '1'))"
    )
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator("body[data-halted]")).to_have_count(1)
    assert posts == []
    expect(page.locator(tid("run-overlay"))).to_have_count(0)


@pytest.mark.parametrize(("width", "scheme"), [(1280, "light"), (375, "dark")])
def test_the_overlay_covers_the_page_and_fits_the_screen(
    page: Page,
    app: FastAPI,
    live_server: LiveServer,
    fake_mealie: FakeMealie,
    width: int,
    scheme: str,
) -> None:
    held: list[object] = []
    app.state.run_launcher = held.append
    page.set_viewport_size({"width": width, "height": 800})
    page.emulate_media(color_scheme="dark" if scheme == "dark" else "light")
    _connect_and_open_form(page, live_server, fake_mealie)
    # Document coordinates: clicking may scroll the page.
    place = (
        "(() => { const r = document.querySelector('#plan-form').getBoundingClientRect();"
        " return [r.x + scrollX, r.y + scrollY, r.width, r.height,"
        " document.documentElement.scrollHeight]; })()"
    )
    form = page.evaluate(place)
    page.get_by_role("button", name="Make plan").click()
    overlay = page.locator(tid("run-overlay"))
    expect(overlay).to_be_visible()
    assert overlay.bounding_box() == {"x": 0, "y": 0, "width": width, "height": 800}
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert page.evaluate(place) == form  # the overlay container adds no space
    page.screenshot(path=f"test-results/run-overlay-{width}-{scheme}.png")
    # Polling picks up what the run reports; each state is also written out in words.
    run_id = (overlay.get_attribute("hx-get") or "").rsplit("/", 1)[-1]
    reporter = app.state.runs.reporter(run_id)
    reporter.done(RunStep.READ)
    reporter.warn(RunStep.SORT, "Couldn't classify some recipes.")
    reporter.skip(RunStep.BUILD)
    reporter.start(RunStep.CHECK)
    reporter.found(1, 3)
    expect(page.locator(tid("run-found"))).to_have_text("1 of 3 found")
    expect(page.locator(tid("run-step-read"))).to_contain_text("Done")
    page.screenshot(path=f"test-results/run-overlay-states-{width}-{scheme}.png")
    assert len(held) == 1
    job = held[0]
    assert callable(job)
    job()
    expect(page.locator(tid("plan-grid"))).to_be_visible()


@pytest.mark.parametrize(("width", "scheme"), [(1280, "light"), (375, "dark")])
def test_regenerate_overlay_and_plan_list_fit_the_screen(
    page: Page,
    app: FastAPI,
    live_server: LiveServer,
    fake_mealie: FakeMealie,
    width: int,
    scheme: str,
) -> None:
    held: list[object] = []
    app.state.run_launcher = held.append
    page.set_viewport_size({"width": width, "height": 800})
    page.emulate_media(color_scheme="dark" if scheme == "dark" else "light")
    _connect_and_open_form(page, live_server, fake_mealie)
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("run-overlay"))).to_be_visible()
    job = held.pop()
    assert callable(job)
    job()
    expect(page.locator(tid("plan-grid"))).to_be_visible()
    plan_url = page.url

    page.get_by_role("button", name="Regenerate").click()
    expect(page.locator(tid("run-overlay"))).to_be_visible()
    expect(page.locator(tid("run-step-read"))).to_have_count(0)
    expect(page.locator(tid("run-step-sort"))).to_have_attribute("data-state", "skipped")
    expect(page.locator(tid("plan-grid"))).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    page.screenshot(path=f"test-results/regenerate-overlay-{width}-{scheme}.png")
    job = held.pop()
    assert callable(job)
    job()
    expect(page.locator(tid("run-overlay"))).to_have_count(0)
    expect(page).to_have_url(plan_url)

    page.goto(live_server.url + "/")
    link = page.locator(tid("plans-link"))
    box = link.bounding_box()
    assert box is not None
    assert width > 375 or box["height"] >= 44
    page.screenshot(path=f"test-results/plan-form-link-{width}-{scheme}.png", full_page=True)
    link.click()
    expect(page.locator(tid("plan-list"))).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    for item in page.locator(f"{tid('plan-list')} a").all():
        box = item.bounding_box()
        assert box is not None
        assert box["height"] >= 44
    page.screenshot(path=f"test-results/plan-list-{width}-{scheme}.png")
