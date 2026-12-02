"""Settings cards in a real browser: Mealie and AI provider flows, widths, and request origins."""

from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from mealie_manager.domain.models import ModelInfo
from tests.browser.conftest import assert_same_origin, setup_and_login, tid
from tests.conftest import LiveServer
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

pytestmark = pytest.mark.browser

PROVIDER_KEY = "sk-test-9876"
# Invented ids: the recommended (mini) one is not the newest, and is long enough to stress a phone.
RECOMMENDED_MODEL = "gpt-9-mini-2099-01-01-preview"
PICKER_MODELS = (
    ModelInfo("gpt-9", 30, True),
    ModelInfo(RECOMMENDED_MODEL, 20, True),
    ModelInfo("gpt-8", 10, True),
)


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
    spilled = page.evaluate(
        "[...document.querySelectorAll('.summary-card [role=status]')].filter(e =>"
        " e.getBoundingClientRect().bottom >"
        " e.closest('.summary-card').getBoundingClientRect().bottom).length"
    )
    assert spilled == 0, f"{testid} at {width}: a status line spills out of its card"
    if width > 375:
        return
    controls = page.locator("main button, main a.btn, main select, #ai-providers input")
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


def _check_picker_key(page: Page, width: int) -> None:
    """Save waits for a check; the check selects the recommended model, not the newest."""
    page.select_option("#provider-picker", "openai")
    expect(page.locator(tid("provider-openai-form"))).to_be_visible()
    page.fill("#provider-openai-api-key", PROVIDER_KEY)
    select = page.locator(tid("provider-model-select"))
    expect(page.locator(tid("provider-save"))).to_be_disabled()
    expect(select).to_have_count(0)
    _check_fits(page, "provider-openai-form", width)

    page.locator(tid("provider-check")).click()
    expect(page.locator(tid("provider-openai-status"))).to_have_text(
        "Key accepted — choose a model"
    )
    expect(select).to_have_value(RECOMMENDED_MODEL)
    expect(select.locator("option:checked")).to_have_text(f"{RECOMMENDED_MODEL} (recommended)")
    expect(page.locator(tid("provider-save"))).to_be_enabled()
    _check_fits(page, "provider-openai-form", width)


def _choose_and_save(page: Page, model: str, width: int) -> None:
    page.locator(tid("provider-model-select")).select_option(model)
    page.locator(tid("provider-save")).click()
    expect(page.locator(tid("provider-model"))).to_have_text(f"Model: {model}")
    _check_fits(page, "provider-card", width)


def _open_change_model(page: Page, current: str, width: int) -> None:
    page.locator(tid("provider-change-model")).click()
    expect(page.locator(tid("provider-model-select"))).to_have_value(current)
    expect(page.locator(tid("provider-model-save"))).to_be_visible()
    expect(page.locator(tid("provider-model-cancel"))).to_be_visible()
    _check_fits(page, "provider-model-select", width)


def _expect_card_model(page: Page, model: str, width: int) -> None:
    """The card shows ``model`` with no dropdown, both now and after a reload."""
    for reload in (False, True):
        if reload:
            page.reload()
        expect(page.locator(tid("provider-model-select"))).to_have_count(0)
        expect(page.locator(tid("provider-model"))).to_have_text(f"Model: {model}")
        _check_fits(page, "provider-card", width)


@pytest.mark.parametrize("width", [1280, 375])
def test_model_picker_flow(
    page: Page, live_server: LiveServer, fake_finder: FakeUrlFinder, width: int
) -> None:
    fake_finder.models = list(PICKER_MODELS)
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    page.set_viewport_size({"width": width, "height": 800})
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")

    _check_picker_key(page, width)
    _choose_and_save(page, "gpt-8", width)

    _open_change_model(page, "gpt-8", width)
    page.locator(tid("provider-model-select")).select_option("gpt-9")
    page.locator(tid("provider-model-cancel")).click()
    _expect_card_model(page, "gpt-8", width)

    _open_change_model(page, "gpt-8", width)
    page.locator(tid("provider-model-select")).select_option("gpt-9")
    page.locator(tid("provider-model-save")).click()
    _expect_card_model(page, "gpt-9", width)

    assert_same_origin(urls, live_server)


def _assert_one_row(page: Page, first: str, second: str, width: int) -> None:
    """``first`` is left of ``second`` at the same height; on a phone the dropdown is above."""
    left = page.locator(tid(first)).bounding_box()
    right = page.locator(tid(second)).bounding_box()
    assert left is not None
    assert right is not None
    assert left["y"] == right["y"], f"{first} and {second} at {width} are not on one row"
    assert left["x"] < right["x"]
    select = page.locator(tid("provider-model-select"))
    # The card on a wide screen puts the dropdown beside its buttons, not above them.
    if select.count() and (width <= 375 or first == "provider-check"):
        box = select.bounding_box()
        assert box is not None
        assert box["y"] + box["height"] <= left["y"]


def _press_and_await_check(page: Page, press: Callable[[], None]) -> None:
    """Run ``press`` and wait until htmx has swapped in and wired up the Check key reply."""
    page.locator(tid("provider-check")).evaluate("e => e.setAttribute('data-stale', '1')")
    with page.expect_response(lambda r: r.url.endswith("/settings/providers/openai/test")):
        press()
    # htmx binds the new button when the swap settles, slightly after it appears.
    page.wait_for_function(
        "document.querySelector('#provider-check-key:not([data-stale])')"
        "?.['htmx-internal-data']?.listenerInfos?.length > 0"
    )
    expect(page.locator(tid("provider-picker"))).to_be_visible()


@pytest.mark.parametrize("width", [1280, 375])
def test_check_key_and_save_row(
    page: Page, live_server: LiveServer, fake_finder: FakeUrlFinder, width: int
) -> None:
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    page.set_viewport_size({"width": width, "height": 800})
    setup_and_login(page, live_server)
    page.goto(live_server.url + "/settings")
    page.select_option("#provider-picker", "openai")
    expect(page.locator(tid("provider-openai-form"))).to_be_visible()
    _assert_one_row(page, "provider-check", "provider-save", width)
    key = page.locator("#provider-openai-api-key")
    check = page.locator(tid("provider-check"))
    save = page.locator(tid("provider-save"))
    key.fill(PROVIDER_KEY)
    expect(save).to_be_disabled()
    _check_fits(page, "provider-openai-form", width)

    _press_and_await_check(page, check.click)
    expect(page.locator(tid("provider-model-select"))).to_be_visible()
    expect(check).to_be_focused()
    expect(save).to_be_enabled()
    _assert_one_row(page, "provider-check", "provider-save", width)
    _check_fits(page, "provider-openai-form", width)

    _press_and_await_check(page, check.click)
    assert fake_finder.key_checks == [PROVIDER_KEY] * 2
    _press_and_await_check(page, lambda: key.press("Enter"))
    assert fake_finder.key_checks == [PROVIDER_KEY] * 3
    expect(page.locator(tid("provider-card"))).to_have_count(0)

    page.locator(tid("provider-save")).click()
    expect(page.locator(tid("provider-card"))).to_be_visible()
    page.locator(tid("provider-change-model")).click()
    expect(page.locator(tid("provider-model-select"))).to_be_visible()
    _assert_one_row(page, "provider-model-save", "provider-model-cancel", width)
    _check_fits(page, "provider-model-select", width)
    assert_same_origin(urls, live_server)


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
    assert_same_origin(urls, live_server)
