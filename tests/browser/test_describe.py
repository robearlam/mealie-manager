"""Fill in from a description, then Enter to make the plan (F81)."""

from playwright.sync_api import Page, Request, expect

from tests.browser.conftest import commit_plan_field, tid, wait_for_plan
from tests.browser.test_run_flows import _link_provider
from tests.browser.test_run_overlay import _connect_and_open_form
from tests.conftest import LiveServer
from tests.fakes.fake_llm import FakeDescriber
from tests.fakes.fake_mealie import FakeMealie

TOKEN = "zebra-quartz-7731"
WORDS = f"three dinners {TOKEN}"


def test_the_description_stays_in_the_box_and_enter_makes_the_plan(
    page: Page,
    live_server: LiveServer,
    fake_mealie: FakeMealie,
    fake_describer: FakeDescriber,
) -> None:
    requests: list[Request] = []
    page.on("request", lambda request: requests.append(request))
    _connect_and_open_form(page, live_server, fake_mealie)
    _link_provider(page, live_server)
    fake_describer.answer({"days": 3})
    box = page.locator(tid("plan-description"))

    box.fill(WORDS)
    # Straight from an edited field to Fill in: the field's re-render must not lose the reply.
    page.locator("#plan-days").fill("5")
    page.locator(tid("describe-fill")).click()
    expect(page.locator(tid("describe-status"))).to_have_text(
        "Filled in from your description. Check the settings, then make the plan."
    )
    expect(page.locator("#plan-days")).to_have_value("3")
    expect(box).to_have_value(WORDS)

    commit_plan_field(page, "#plan-people", "4")
    expect(box).to_have_value(WORDS)

    # htmx wires up swapped-in buttons when the swap settles, a moment after it shows.
    expect(page.locator(".htmx-settling")).to_have_count(0)
    page.locator("#plan-days").press("Enter")
    wait_for_plan(page)

    (made,) = [r for r in requests if r.method == "POST" and r.url.endswith("/plans")]
    assert made.headers.get("hx-request") == "true"
    assert "description" not in (made.post_data or "")
    assert [r.url for r in requests if TOKEN in r.url] == []
