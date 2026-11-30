from playwright.sync_api import Page, expect

from tests.browser.conftest import setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie

DASH = chr(0x2013)


def test_connect_mealie_generate_edit_and_save_a_plan(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Chili", ["beans", "rice", "onion"], servings=4)
    fake_mealie.add_recipe("Bean burritos", ["beans", "rice", "tortilla"], servings=4)
    fake_mealie.add_recipe("Fried rice", ["rice", "onion", "egg"], servings=4)
    setup_and_login(page, live_server)

    page.goto(live_server.url + "/settings")
    page.fill("#mealie-base-url", fake_mealie.base_url)
    page.fill("#mealie-api-key", fake_mealie.api_key)
    page.locator(tid("mealie-form")).get_by_role("button", name="Save", exact=True).click()
    expect(page.locator(tid("mealie-status"))).to_contain_text("Connected")

    page.goto(live_server.url + "/")
    # Each committed change re-renders the form over HTMX; wait for that swap before the next.
    for field, value in (("#plan-start", "2026-12-01"), ("#plan-days", "2")):
        page.fill(field, value)
        page.locator(field).blur()
        page.wait_for_load_state("networkidle")
        expect(page.locator(field)).to_have_value(value)
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("plan-grid"))).to_be_visible()

    page.locator(tid("clear-2026-12-02-dinner")).get_by_role("button", name="Clear").click()
    expect(page.locator(tid("slot-2026-12-02-dinner"))).to_have_attribute("data-kind", "empty")

    kept = page.locator(tid("slot-2026-12-01-dinner"))
    recipe_id = kept.get_attribute("data-recipe-id")
    page.get_by_role("button", name="Save to Mealie").click()
    expect(page.locator(tid("save-status"))).to_contain_text("Saved 1 of 1")
    expect(page.locator(tid("save-result-2026-12-01-dinner"))).to_contain_text("Saved")

    assert len(fake_mealie.mealplans) == 1
    entry = fake_mealie.mealplans[0]
    assert (entry.date.isoformat(), entry.entry_type) == ("2026-12-01", "dinner")
    assert entry.recipe_id == recipe_id
    assert len(fake_mealie.shopping_lists) == 1
    shopping = fake_mealie.shopping_lists[0]
    assert shopping.name == f"Mealie Manager 2026-12-01{DASH}2026-12-02"
    assert shopping.recipe_ids == [recipe_id]
