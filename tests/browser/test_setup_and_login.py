from playwright.sync_api import Page, expect

from tests.acceptance.helpers import PASSWORD
from tests.browser.conftest import setup_and_login, tid
from tests.conftest import LiveServer


def test_first_run_setup_then_login(page: Page, live_server: LiveServer) -> None:
    setup_and_login(page, live_server)

    page.locator(tid("nav-logout")).click()
    expect(page.locator(tid("login-form"))).to_be_visible()

    page.fill("#password", "not the right password")
    page.get_by_role("button", name="Log in").click()
    expect(page.locator(tid("login-error"))).to_be_visible()

    page.fill("#password", PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page.locator(tid("plan-form"))).to_be_visible()
