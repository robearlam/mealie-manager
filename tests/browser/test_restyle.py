"""Restyle checks that only a real browser can see: focus, phone layout, dark mode, origins."""

from urllib.parse import urlparse

import pytest
from playwright.sync_api import Page, expect

from tests.browser.conftest import commit_plan_field, setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie

pytestmark = pytest.mark.browser


def _make_plan(page: Page, live_server: LiveServer, fake_mealie: FakeMealie) -> None:
    """Log in, connect Mealie, and make a 3-day plan; ends with the plan grid visible."""
    fake_mealie.add_recipe("Bean burritos", ["beans", "rice", "tortilla"], servings=4)
    fake_mealie.add_recipe("Rice and beans", ["beans", "rice", "onion"], servings=4)
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    page.fill("#mealie-base-url", fake_mealie.base_url)
    page.fill("#mealie-api-key", fake_mealie.api_key)
    page.locator(tid("mealie-form")).get_by_role("button", name="Save", exact=True).click()
    expect(page.locator(tid("mealie-status"))).to_contain_text("Connected")
    page.goto(live_server.url + "/")
    for field, value in (("#plan-start", "2026-12-01"), ("#plan-days", "3")):
        commit_plan_field(page, field, value)
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("plan-grid"))).to_be_visible()


def _tab_to(page: Page, testid: str) -> None:
    """Press Tab (at most 15 times) until the element with this test id has focus."""
    selector = tid(testid)
    for _ in range(15):
        page.keyboard.press("Tab")
        if page.evaluate("(s) => document.activeElement?.matches(s) ?? false", selector):
            return
    raise AssertionError(f"Tab never reached {testid} in 15 presses")


def test_keyboard_focus_shows_a_2px_outline_on_button_and_link(
    page: Page, live_server: LiveServer
) -> None:
    setup_and_login(page, live_server)
    for testid in ("nav-logout", "nav-plan"):
        page.locator("body").click(position={"x": 1, "y": 1})
        page.evaluate("document.activeElement?.blur()")
        _tab_to(page, testid)
        style = page.locator(tid(testid)).evaluate(
            "el => [getComputedStyle(el).outlineStyle, getComputedStyle(el).outlineWidth]"
        )
        assert style == ["solid", "2px"], f"{testid}: {style}"


def test_phone_plan_page_stacks_day_cards_without_horizontal_scroll(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    page.set_viewport_size({"width": 375, "height": 800})
    _make_plan(page, live_server, fake_mealie)
    expect(page.locator(tid("plan-grid"))).to_be_visible()
    widths = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    assert widths[0] <= widths[1]
    first = page.locator('[data-testid^="slot-2026-12-01-"]').first.bounding_box()
    second = page.locator('[data-testid^="slot-2026-12-02-"]').first.bounding_box()
    assert first is not None
    assert second is not None
    assert abs(first["x"] - second["x"]) <= 1
    assert second["y"] >= first["y"] + first["height"] - 1


def test_dark_mode_changes_the_page_background(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    _make_plan(page, live_server, fake_mealie)
    read = "getComputedStyle(document.body).backgroundColor"
    page.emulate_media(color_scheme="light")
    light = page.evaluate(read)
    page.emulate_media(color_scheme="dark")
    dark = page.evaluate(read)
    assert light != dark


def test_pages_load_only_from_the_live_server(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    _make_plan(page, live_server, fake_mealie)
    page.goto(live_server.url + "/settings")
    page.evaluate("document.fonts.ready.then(() => true)")
    page.goto(live_server.url + "/")
    page.evaluate("document.fonts.ready.then(() => true)")
    origin = urlparse(live_server.url).netloc
    checked = [u for u in urls if not u.startswith(("data:", "blob:"))]
    outside = [u for u in checked if urlparse(u).netloc != origin]
    # Mealie's fake base URL is only used server-side, so the browser must never request it.
    assert outside == []
    assert any(urlparse(u).path.endswith(".woff2") for u in checked)
