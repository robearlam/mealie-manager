"""Browser-test helpers: every test here is a Playwright flow against ``live_server``."""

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


def setup_and_login(page: Page, live_server: LiveServer) -> None:
    """First-run setup through the UI; leaves the browser logged in on the plan form."""
    page.goto(live_server.url + "/")
    expect(page.locator(tid("setup-form"))).to_be_visible()
    page.fill("#password", PASSWORD)
    page.fill("#password_confirm", PASSWORD)
    page.get_by_role("button", name="Set password").click()
    expect(page.locator(tid("plan-form"))).to_be_visible()
