from playwright.sync_api import Page, expect

from tests.browser.conftest import assert_no_overflow, commit_plan_field, setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie

LONG_NAME = "Extraordinarily-long-recipe-name-with-no-natural-break-points-anywhere-at-all"


def test_level_chips_and_figures_fit_a_phone_in_light_and_dark(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    for name in (LONG_NAME, f"{LONG_NAME}-again"):
        fake_mealie.add_recipe(name, ["beans", "rice"], calories="350 kcal", protein="32 g")
    page.set_viewport_size({"width": 375, "height": 800})
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    page.fill("#mealie-base-url", fake_mealie.base_url)
    page.fill("#mealie-api-key", fake_mealie.api_key)
    page.locator(tid("mealie-form")).get_by_role("button", name="Save", exact=True).click()
    expect(page.locator(tid("mealie-status"))).to_contain_text("Connected")
    page.fill("#provider-anthropic-api-key", "sk-test-1234")
    page.locator(tid("provider-check")).click()
    expect(page.locator(tid("provider-model-select"))).to_have_value("m1")
    page.locator(tid("provider-save")).click()
    expect(page.locator(tid("provider-key-mask"))).to_be_visible()

    page.goto(live_server.url + "/")
    for preference in ("lower_calorie", "higher_protein", "lower_cost"):
        # The tick re-renders the form; the marker vanishing proves the swap landed.
        page.evaluate("document.querySelector('#plan-form').setAttribute('data-stale', '1')")
        page.check(f"#plan-preference-{preference}")
        expect(page.locator("#plan-form[data-stale]")).to_have_count(0)
        expect(page.locator(f"#plan-preference-{preference}")).to_be_checked()
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("plan-grid"))).to_be_visible()

    for measure in ("calorie", "protein"):
        expect(page.locator(tid(f"level-{measure}")).first).to_be_visible()
    for name in ("lower-calorie", "higher-protein", "lower-cost"):
        expect(page.locator(tid(f"summary-{name}"))).to_be_visible()
    assert_no_overflow(page)
    page.emulate_media(color_scheme="dark")
    assert_no_overflow(page)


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
