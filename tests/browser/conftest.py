"""Browser-test helpers: every test here is a Playwright flow against ``live_server``."""

from urllib.parse import urlparse

import pytest
from playwright.sync_api import Page, expect

from tests.acceptance.helpers import PASSWORD
from tests.conftest import LiveServer


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "tests/browser" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.browser)


def tid(name: str) -> str:
    return f'[data-testid="{name}"]'


def commit_plan_field(page: Page, selector: str, value: str) -> None:
    """Fill a plan-form field and wait until the HTMX re-render of the form has landed."""
    # The outerHTML swap replaces the form node, so the marker vanishing proves the swap is done.
    # Set it first: the change event may fire on fill (date inputs) or on blur (number inputs).
    page.evaluate("document.querySelector('#plan-form').setAttribute('data-stale', '1')")
    field = page.locator(selector)
    if field.get_attribute("type") == "date":
        field.fill(value)
    else:
        # Real typing, then Tab: a programmatic fill does not fire `change` on a number input.
        field.click()
        page.keyboard.press("ControlOrMeta+A")
        page.keyboard.type(value)
        page.keyboard.press("Tab")
    expect(page.locator("#plan-form[data-stale]")).to_have_count(0)
    expect(page.locator(selector)).to_have_value(value)


def assert_same_origin(urls: list[str], live_server: LiveServer) -> None:
    """Every recorded request went to the live server (inline data and blobs aside)."""
    origin = urlparse(live_server.url).netloc
    checked = [u for u in urls if not u.startswith(("data:", "blob:"))]
    assert checked
    assert [u for u in checked if urlparse(u).netloc != origin] == []


def assert_no_overflow(page: Page) -> None:
    """The page does not scroll sideways."""
    page.evaluate("document.fonts.ready.then(() => true)")
    scroll, client = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    assert scroll <= client, f"{page.url}: {scroll} > {client}"


def setup_and_login(page: Page, live_server: LiveServer) -> None:
    """First-run setup through the UI; leaves the browser logged in on the plan form."""
    page.goto(live_server.url + "/")
    expect(page.locator(tid("setup-form"))).to_be_visible()
    page.fill("#password", PASSWORD)
    page.fill("#password_confirm", PASSWORD)
    page.get_by_role("button", name="Set password").click()
    expect(page.locator(tid("plan-form"))).to_be_visible()
