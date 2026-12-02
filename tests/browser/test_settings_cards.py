"""Settings cards in a real browser: Mealie and AI provider flows, widths, and request origins."""

from urllib.parse import urlparse

import pytest
from playwright.sync_api import Page, expect

from tests.browser.conftest import setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_mealie import FakeMealie

pytestmark = pytest.mark.browser

PROVIDER_KEY = "sk-test-9876"


def _mealie_test(page: Page, fake_mealie: FakeMealie) -> None:
    page.fill("#mealie-base-url", fake_mealie.base_url)
    page.fill("#mealie-api-key", fake_mealie.api_key)
    form = page.locator(tid("mealie-form"))
    form.get_by_role("button", name="Test connection", exact=True).click()
    expect(page.locator(tid("mealie-status"))).to_contain_text("Connected")
    expect(page.locator("#mealie-base-url")).to_have_value(fake_mealie.base_url)
    expect(page.locator("#mealie-api-key")).to_have_value(fake_mealie.api_key)


def _mealie_save(page: Page, fake_mealie: FakeMealie) -> None:
    page.locator(tid("mealie-form")).get_by_role("button", name="Save", exact=True).click()
    expect(page.locator(tid("mealie-card"))).to_be_visible()
    expect(page.locator(tid("mealie-url"))).to_have_text(fake_mealie.base_url)
    expect(page.locator(tid("mealie-key-mask"))).to_have_text("••••" + fake_mealie.api_key[-4:])


def _provider_test(page: Page) -> None:
    page.select_option("#provider-picker", "openai")
    expect(page.locator(tid("provider-openai-form"))).to_be_visible()
    page.fill("#provider-openai-api-key", PROVIDER_KEY)
    expect(page.locator(tid("provider-save"))).to_be_disabled()
    page.locator(tid("provider-check")).click()
    expect(page.locator(tid("provider-openai-status"))).to_have_text(
        "Key accepted — choose a model"
    )
    expect(page.locator("#provider-openai-api-key")).to_have_value(PROVIDER_KEY)
    # The fake key lists o1 (newest) and o2; neither is a recommended family, so o1 is selected.
    expect(page.locator(tid("provider-model-select"))).to_have_value("o1")
    expect(page.locator(tid("provider-save"))).to_be_enabled()


def _provider_save(page: Page) -> None:
    page.locator(tid("provider-save")).click()
    expect(page.locator(tid("provider-card"))).to_be_visible()
    expect(page.locator(tid("provider-name"))).to_be_visible()
    expect(page.locator(tid("provider-key-mask"))).to_have_text("••••9876")
    expect(page.locator(tid("provider-model"))).to_have_text("Model: o1")


def test_mealie_connection_card_flow(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    _mealie_test(page, fake_mealie)
    _mealie_save(page, fake_mealie)

    page.locator(tid("mealie-remove")).click()
    expect(page.locator(tid("mealie-remove-prompt"))).to_be_visible()
    page.locator(tid("mealie-remove-cancel")).click()
    expect(page.locator(tid("mealie-card"))).to_be_visible()
    expect(page.locator(tid("mealie-remove-prompt"))).to_have_count(0)

    page.locator(tid("mealie-remove")).click()
    expect(page.locator(tid("mealie-remove-prompt"))).to_be_visible()
    page.locator(tid("mealie-remove-confirm")).get_by_role("button").click()
    expect(page.locator(tid("mealie-form"))).to_be_visible()
    expect(page.locator("#mealie-base-url")).to_have_value("")
    expect(page.locator("#mealie-api-key")).to_have_value("")
    assert fake_mealie.writes == []


def test_ai_provider_card_flow(page: Page, live_server: LiveServer) -> None:
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    _provider_test(page)
    _provider_save(page)

    page.locator(tid("provider-remove")).click()
    expect(page.locator(tid("provider-remove-prompt"))).to_be_visible()
    page.locator(tid("provider-remove-cancel")).click()
    expect(page.locator(tid("provider-card"))).to_be_visible()
    expect(page.locator(tid("provider-remove-prompt"))).to_have_count(0)

    page.locator(tid("provider-remove")).click()
    expect(page.locator(tid("provider-remove-prompt"))).to_be_visible()
    page.locator(tid("provider-remove-confirm")).get_by_role("button").click()
    expect(page.locator(tid("provider-picker"))).to_be_visible()
    expect(page.locator(tid("provider-anthropic-form"))).to_be_visible()
    expect(page.locator("#provider-anthropic-api-key")).to_have_value("")


def _check_fits(page: Page, testid: str, width: int) -> None:
    """The state is visible, the page does not scroll sideways, and phone targets are 44 px."""
    expect(page.locator(tid(testid))).to_be_visible()
    page.evaluate("document.fonts.ready.then(() => true)")
    scroll, client = page.evaluate(
        "[document.documentElement.scrollWidth, document.documentElement.clientWidth]"
    )
    wide = page.evaluate(
        "[...document.querySelectorAll('body *')]"
        ".filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth)"
        ".map(e => e.tagName + ' ' + (e.dataset.testid || e.className)).slice(0, 8)"
    )
    assert scroll <= client, f"{testid} at {width}: {scroll} > {client}: {wide}"
    if width > 375:
        return
    controls = page.locator("main button, main a.btn")
    for index in range(controls.count()):
        control = controls.nth(index)
        if not control.is_visible():
            continue
        box = control.bounding_box()
        assert box is not None
        assert box["height"] >= 44, f"{testid}: control {index} is {box['height']}px high"


@pytest.mark.parametrize("width", [1280, 375])
def test_settings_card_states_fit_at_width(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie, width: int
) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    _check_fits(page, "mealie-form", width)
    _mealie_test(page, fake_mealie)
    _mealie_save(page, fake_mealie)
    _check_fits(page, "mealie-card", width)
    page.locator(tid("mealie-remove")).click()
    _check_fits(page, "mealie-remove-prompt", width)
    page.locator(tid("mealie-remove-cancel")).click()
    expect(page.locator(tid("mealie-card"))).to_be_visible()

    _check_fits(page, "provider-picker", width)
    _provider_test(page)
    _check_fits(page, "provider-openai-form", width)
    _provider_save(page)
    _check_fits(page, "provider-card", width)
    page.locator(tid("provider-remove")).click()
    _check_fits(page, "provider-remove-prompt", width)


def test_settings_flows_make_no_external_requests(
    page: Page, live_server: LiveServer, fake_mealie: FakeMealie
) -> None:
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    _mealie_test(page, fake_mealie)
    _mealie_save(page, fake_mealie)
    page.locator(tid("mealie-remove")).click()
    page.locator(tid("mealie-remove-confirm")).get_by_role("button").click()
    expect(page.locator(tid("mealie-form"))).to_be_visible()
    _provider_test(page)
    _provider_save(page)
    page.locator(tid("provider-remove")).click()
    page.locator(tid("provider-remove-confirm")).get_by_role("button").click()
    expect(page.locator(tid("provider-picker"))).to_be_visible()
    page.evaluate("document.fonts.ready.then(() => true)")
    origin = urlparse(live_server.url).netloc
    checked = [u for u in urls if not u.startswith(("data:", "blob:"))]
    assert [u for u in checked if urlparse(u).netloc != origin] == []
