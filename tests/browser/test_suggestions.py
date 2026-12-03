from urllib.parse import urlsplit

from fastapi import FastAPI
from playwright.sync_api import Page, expect
from sqlalchemy import update

from mealie_manager.db.models import Suggestion
from tests.acceptance.helpers import add_page
from tests.browser.conftest import assert_no_overflow, setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

URL_A = "https://cooking.example.com/chicken-rice-bowl"
URL_B = "https://kitchen.example.org/chicken-fried-rice"
LONG_ERROR = (
    "Could not reach Mealie at https://mealie.a-rather-long-household-hostname.example.internal"
    ":9925/with/a/long/path/that/never/breaks/on/its/own"
)


def _connect(page: Page, live_server: LiveServer, fake_mealie: FakeMealie) -> None:
    """Setup, login, a Mealie connection and a linked provider, all through the UI."""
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


def test_read_back_card_fits_and_finishes(
    page: Page,
    live_server: LiveServer,
    app: FastAPI,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"], servings=4)
    add_page(fake_mealie, URL_A, "Chicken rice bowl", ["chicken", "rice"], servings=4)
    fried_rice = ["chicken", "rice", "egg", "lime"]
    add_page(fake_mealie, URL_B, "Chicken fried rice", fried_rice, servings=4)
    fake_finder.urls = [URL_A, URL_B]
    _connect(page, live_server, fake_mealie)
    page.goto(live_server.url + "/")
    page.get_by_role("button", name="Make plan").click()
    expect(page.locator(tid("plan-grid"))).to_be_visible()

    items = page.locator('[data-testid^="suggestion-"][data-status]')
    expect(items).to_have_count(2)
    first_id = (items.nth(0).get_attribute("data-testid") or "").removeprefix("suggestion-")
    card = page.locator(tid(f"suggestion-{first_id}"))
    slug = "chicken-rice-bowl"
    if card.locator(tid("suggestion-url")).inner_text() != URL_A:
        slug = "chicken-fried-rice"
    fake_mealie.fail_detail_on(slug)
    page.locator(tid(f"approve-{first_id}")).get_by_role("button", name="Approve").click()
    message = card.locator(tid("suggestion-readback"))
    expect(message).to_contain_text("Approve again to finish")
    expect(card).to_have_attribute("data-status", "pending")

    # The longest error Mealie gives is an unreachable URL; it must wrap inside the card.
    with app.state.session_factory() as session:
        session.execute(
            update(Suggestion)
            .where(Suggestion.id == int(first_id))
            .values(readback_error=LONG_ERROR)
        )
        session.commit()
    page.reload()
    expect(message).to_contain_text(LONG_ERROR)
    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 900})
        page.screenshot(path=f"test-results/suggestion-readback-{width}.png", full_page=True)
        assert_no_overflow(page)
        card_box = card.bounding_box()
        message_box = message.bounding_box()
        assert card_box is not None
        assert message_box is not None
        assert message_box["x"] + message_box["width"] <= card_box["x"] + card_box["width"] + 1
        for name in ("Approve", "Deny"):
            button = card.get_by_role("button", name=name)
            box = button.bounding_box()
            assert box is not None
            if width == 390:
                assert box["height"] >= 44
            assert box["y"] >= message_box["y"] + message_box["height"]
    page.set_viewport_size({"width": 1280, "height": 720})

    fake_mealie.allow_detail_on(slug)
    page.locator(tid(f"approve-{first_id}")).get_by_role("button", name="Approve").click()
    expect(card).to_have_attribute("data-status", "approved")
    expect(page.locator(tid("suggestion-readback"))).to_have_count(0)
    creates = [r for r in fake_mealie.requests if r.url.path == "/api/recipes/create/url"]
    assert len(creates) == 1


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

    for width in (1280, 390):
        page.set_viewport_size({"width": width, "height": 900})
        assert_no_overflow(page)
        for form, box_id in (("approve", "allow-site"), ("deny", "block-site")):
            action = page.locator(tid(f"{form}-{first_id}"))
            button_box = action.get_by_role("button").bounding_box()
            label_box = action.locator("label").bounding_box()
            card_box = first.bounding_box()
            assert button_box is not None
            assert label_box is not None
            assert card_box is not None
            expect(action.locator(tid(f"{box_id}-{first_id}"))).not_to_be_checked()
            assert label_box["x"] >= button_box["x"] + button_box["width"]
            assert label_box["x"] + label_box["width"] <= card_box["x"] + card_box["width"] + 1
            assert label_box["y"] < button_box["y"] + button_box["height"]
            assert button_box["y"] < label_box["y"] + label_box["height"]
            if width == 390:
                assert button_box["height"] >= 44
                assert label_box["height"] >= 44
    page.set_viewport_size({"width": 1280, "height": 720})

    page.locator(tid(f"allow-site-{first_id}")).check()
    page.locator(tid(f"approve-{first_id}")).get_by_role("button", name="Approve").click()
    expect(first).to_have_attribute("data-status", "approved")
    imported = [r for r in fake_mealie.recipes if r.org_url == first_url]
    assert len(imported) == 1
    slot = page.locator(tid(f"slot-{target}"))
    expect(slot).to_have_attribute("data-kind", "recipe")
    expect(slot).to_have_attribute("data-recipe-id", imported[0].id)

    page.locator(tid(f"block-site-{second_id}")).check()
    page.locator(tid(f"deny-{second_id}")).get_by_role("button", name="Deny").click()
    expect(second).to_have_attribute("data-status", "denied")
    allowed = urlsplit(first_url).hostname
    blocked = urlsplit(second_url).hostname
    assert allowed != blocked
    expect(page.locator(tid("suggestion-status"))).to_contain_text(f"and blocked {blocked}")
    plan_url = page.url
    page.goto(live_server.url + "/settings")
    expect(page.locator(tid(f"site-rule-{allowed}"))).to_have_attribute("data-rule", "allow")
    expect(page.locator(tid(f"site-rule-{blocked}"))).to_have_attribute("data-rule", "deny")
    page.goto(plan_url)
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
