"""Make plan and Regenerate end to end through the overlay, on the real worker thread (ADR-015)."""

import re
import threading
from collections.abc import Sequence

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.browser.conftest import (
    assert_no_overflow,
    assert_same_origin,
    commit_plan_field,
    tid,
)
from tests.browser.test_run_overlay import _connect_and_open_form
from tests.conftest import LiveServer
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

WIDTHS = [1280, 375]


def _record_urls(page: Page) -> list[str]:
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    return urls


def _link_provider(page: Page, live_server: LiveServer) -> None:
    page.goto(live_server.url + "/settings")
    page.select_option("#provider-picker", "openai")
    page.fill("#provider-openai-api-key", "sk-test-9876")
    page.locator(tid("provider-check")).click()
    expect(page.locator(tid("provider-save"))).to_be_enabled()
    page.locator(tid("provider-save")).click()
    expect(page.locator(tid("provider-card"))).to_be_visible()
    page.goto(live_server.url + "/")


def _hold_search(monkeypatch: pytest.MonkeyPatch, finder: FakeUrlFinder) -> threading.Event:
    """Make every web search wait until the returned event is set."""
    release = threading.Event()
    search = finder.find_recipe_urls

    def held(
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        assert release.wait(timeout=10), "the test never released the search step"
        return search(ingredients, count, exclude_domains, exclude_urls)

    monkeypatch.setattr(finder, "find_recipe_urls", held)
    return release


def _expect_states(page: Page, states: dict[str, str]) -> None:
    for step, state in states.items():
        expect(page.locator(tid(f"run-step-{step}"))).to_have_attribute("data-state", state)


def _expect_finished_plan(page: Page) -> None:
    expect(page).to_have_url(re.compile(r"/plans/\d+$"))
    expect(page.locator(tid("plan-grid"))).to_be_visible()
    expect(page.locator(tid("run-overlay"))).to_have_count(0)


def _make_plan_held(page: Page, release: threading.Event, width: int) -> None:
    try:
        page.get_by_role("button", name="Make plan").click()
        _expect_states(
            page,
            {
                "read": "done",
                "sort": "done",
                "build": "done",
                "search": "running",
                "check": "waiting",
            },
        )
        assert_no_overflow(page)
        page.screenshot(path=f"test-results/flow-overlay-{width}.png")
    finally:
        release.set()
    _expect_finished_plan(page)
    assert_no_overflow(page)


def _regenerate_held(page: Page, release: threading.Event, width: int) -> None:
    plan_url = page.url
    release.clear()
    try:
        page.get_by_role("button", name="Regenerate").click()
        _expect_states(page, {"sort": "skipped", "search": "running"})
        expect(page.locator(tid("run-step-read"))).to_have_count(0)
        assert_no_overflow(page)
        page.screenshot(path=f"test-results/flow-regenerate-{width}.png")
    finally:
        release.set()
    expect(page.locator(tid("run-overlay"))).to_have_count(0)
    expect(page.locator(tid("plan-grid"))).to_be_visible()
    expect(page).to_have_url(plan_url)
    assert_no_overflow(page)


@pytest.mark.parametrize("width", WIDTHS)
def test_make_plan_and_regenerate_through_the_overlay(
    page: Page,
    live_server: LiveServer,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    monkeypatch: pytest.MonkeyPatch,
    width: int,
) -> None:
    release = _hold_search(monkeypatch, fake_finder)
    urls = _record_urls(page)
    page.set_viewport_size({"width": width, "height": 800})
    _connect_and_open_form(page, live_server, fake_mealie)
    _link_provider(page, live_server)
    assert_no_overflow(page)

    _make_plan_held(page, release, width)
    _regenerate_held(page, release, width)
    assert_same_origin(urls, live_server)


def _check_choice(page: Page, selector: str) -> None:
    """Tick a checkbox or radio and wait until the HTMX re-render of the form has landed."""
    page.evaluate("document.querySelector('#plan-form').setAttribute('data-stale', '1')")
    page.locator(selector).check()
    expect(page.locator("#plan-form[data-stale]")).to_have_count(0)
    expect(page.locator(selector)).to_be_checked()


def _enter_values(page: Page) -> None:
    commit_plan_field(page, "#plan-start", "2026-12-07")
    commit_plan_field(page, "#plan-days", "3")
    commit_plan_field(page, "#plan-people", "5")
    _check_choice(page, "#plan-meal-lunch")
    _check_choice(page, "#plan-leftovers-same_meal")


def _expect_entered_values(page: Page) -> None:
    expect(page.locator("#plan-start")).to_have_value("2026-12-07")
    expect(page.locator("#plan-days")).to_have_value("3")
    expect(page.locator("#plan-people")).to_have_value("5")
    expect(page.locator("#plan-meal-lunch")).to_be_checked()
    expect(page.locator("#plan-meal-dinner")).to_be_checked()
    expect(page.locator("#plan-leftovers-same_meal")).to_be_checked()


@pytest.mark.parametrize("width", WIDTHS)
def test_back_to_the_form_keeps_the_entered_values(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, width: int
) -> None:
    urls = _record_urls(page)
    page.set_viewport_size({"width": width, "height": 800})
    _connect_and_open_form(page, live_server, fake_mealie)
    _enter_values(page)
    assert_no_overflow(page)
    form_url = live_server.url + "/"

    fake_mealie.api_key = "rotated-key"
    page.get_by_role("button", name="Make plan").click()
    _expect_states(page, {"read": "failed"})
    assert_no_overflow(page)
    page.screenshot(path=f"test-results/flow-overlay-failed-{width}.png")
    page.locator(tid("run-back")).click()

    expect(page.locator(tid("run-overlay"))).to_have_count(0)
    _expect_entered_values(page)
    expect(page.get_by_role("button", name="Make plan")).to_be_enabled()
    expect(page).to_have_url(form_url)
    assert_no_overflow(page)
    assert_same_origin(urls, live_server)


def _box(locator: Locator) -> dict[str, float]:
    box = locator.bounding_box()
    assert box is not None
    return {"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]}


@pytest.mark.parametrize("width", [360, 320])
def test_header_fits_narrow_phones(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, width: int
) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    _connect_and_open_form(page, live_server, fake_mealie)
    expect(page.locator(tid("plan-form"))).to_be_visible()
    assert_no_overflow(page)
    page.screenshot(path=f"test-results/header-{width}.png")

    brand = page.get_by_text("Mealie Manager", exact=True)
    assert _box(brand)["height"] < 36
    assert brand.evaluate("el => el.scrollWidth <= el.clientWidth"), "the brand is cut off"
    for name in ("nav-plan", "nav-settings", "nav-logout"):
        item = _box(page.locator(tid(name)))
        assert item["height"] == 44, f"{name} wraps"
        # 16 px is the phone page padding; the header must not spill into it.
        assert item["x"] + item["width"] <= width - 16, f"{name} overflows the header"


@pytest.mark.parametrize("width", WIDTHS)
def test_new_plan_screen_matches_the_layout(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, width: int
) -> None:
    page.set_viewport_size({"width": width, "height": 860})
    _connect_and_open_form(page, live_server, fake_mealie)
    expect(page.locator(tid("plan-form"))).to_be_visible()
    assert_no_overflow(page)
    page.screenshot(path=f"test-results/new-plan-{width}.png", full_page=True)

    form = _box(page.locator(tid("plan-form")))
    panel = _box(page.get_by_role("complementary"))
    if width > 375:
        assert panel["x"] >= form["x"] + form["width"]
        return
    assert panel["y"] >= form["y"] + form["height"]
    # One line each in the header: the 24 px brand and the 44 px Log out button do not wrap.
    assert _box(page.get_by_text("Mealie Manager", exact=True))["height"] < 36
    assert _box(page.locator(tid("nav-logout")))["height"] == 44
    targets = [
        page.get_by_role("button", name="Make plan"),
        *page.locator(f"{tid('plan-form')} fieldset label").all(),
        *(page.locator(f"#plan-{name}") for name in ("start", "days", "people")),
    ]
    assert len(targets) == 13  # button, 3 meals, 3 leftovers, 3 preferences, 3 fields
    for target in targets:
        assert _box(target)["height"] >= 44, f"{target} is under 44px high"
