from playwright.sync_api import Page, expect

from tests.acceptance.helpers import add_page
from tests.browser.conftest import setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

URL_A = "https://cooking.example.com/chicken-rice-bowl"
URL_B = "https://kitchen.example.org/chicken-fried-rice"


def test_approve_one_suggestion_and_deny_another(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"], servings=4)
    fake_mealie.add_recipe("Chili", ["beans", "rice", "onion"], servings=4)
    fake_mealie.add_recipe("Bean burritos", ["beans", "rice", "tortilla"], servings=4)
    fake_mealie.add_recipe("Fried rice", ["rice", "onion", "egg"], servings=4)
    add_page(fake_mealie, URL_A, "Chicken rice bowl", ["chicken", "rice"], servings=4)
    fried_rice = ["chicken", "rice", "egg", "lime"]
    add_page(fake_mealie, URL_B, "Chicken fried rice", fried_rice, servings=4)
    fake_finder.urls = [URL_A, URL_B]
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
    expect(page.locator(tid("provider-model"))).to_have_text("Model: m1")

    page.goto(live_server.url + "/")
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("plan-grid"))).to_be_visible()

    items = page.locator('[data-testid^="suggestion-"][data-status]')
    expect(items).to_have_count(2)
    expect(page.locator('[data-testid^="suggestion-"][data-status="pending"]')).to_have_count(2)
    assert fake_mealie.writes == []
    expect(items.nth(0).locator('[data-shared="true"]').first).to_be_visible()
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 900})
        page.screenshot(path=f"test-results/suggestion-cards-{width}.png", full_page=True)
    page.set_viewport_size({"width": 1280, "height": 720})

    first_id = (items.nth(0).get_attribute("data-testid") or "").removeprefix("suggestion-")
    second_id = (items.nth(1).get_attribute("data-testid") or "").removeprefix("suggestion-")
    first = page.locator(tid(f"suggestion-{first_id}"))
    second = page.locator(tid(f"suggestion-{second_id}"))
    first_url = first.locator(tid("suggestion-url")).inner_text()
    second_url = second.locator(tid("suggestion-url")).inner_text()
    target = first.get_attribute("data-placement")
    assert target not in (None, "none")
    assert first.get_attribute("data-placement-kind") != "none"

    page.locator(tid(f"approve-{first_id}")).get_by_role("button", name="Approve").click()
    expect(first).to_have_attribute("data-status", "approved")
    imported = [r for r in fake_mealie.recipes if r.org_url == first_url]
    assert len(imported) == 1
    slot = page.locator(tid(f"slot-{target}"))
    expect(slot).to_have_attribute("data-kind", "recipe")
    expect(slot).to_have_attribute("data-recipe-id", imported[0].id)

    page.locator(tid(f"deny-{second_id}")).get_by_role("button", name="Deny").click()
    expect(second).to_have_attribute("data-status", "denied")
    expect(page.locator(tid(f"approve-{second_id}"))).to_have_count(0)
    expect(page.locator(tid(f"deny-{second_id}"))).to_have_count(0)
    assert all(r.org_url != second_url for r in fake_mealie.recipes)

    # Find more stays on a plan with no suggestions.
    fake_finder.urls = []
    page.goto(live_server.url + "/")
    page.get_by_role("button", name="Make plan").click()
    button = page.locator(tid("find-more")).get_by_role("button", name="Find more")
    expect(button).to_be_visible()
    expect(page.locator(tid("suggestions"))).to_have_count(0)
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 900})
        page.screenshot(path=f"test-results/find-more-no-suggestions-{width}.png", full_page=True)
    box = button.bounding_box()
    assert box is not None
    assert box["height"] >= 44
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
