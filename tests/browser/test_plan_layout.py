from playwright.sync_api import Page, expect

from tests.browser.conftest import commit_plan_field, setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie

LONG_NAME = "Extraordinarily-long-recipe-name-with-no-natural-break-points-anywhere-at-all"


def test_plan_page_has_no_horizontal_scroll_on_a_phone(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe(LONG_NAME, ["beans", "rice", "onion"], servings=4)
    fake_mealie.add_recipe("Bean burritos", ["beans", "rice", "tortilla"], servings=4)
    page.set_viewport_size({"width": 375, "height": 800})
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

    widths = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    assert widths[0] <= widths[1]
