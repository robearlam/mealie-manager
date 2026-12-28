"""Change PRD 014, N3: describe the plan in words.

Contract (testing standard): ``fake_describer`` offers ``answer(settings, unsupported=False)``,
``fail = True`` and ``calls`` (each with ``.description`` and ``.today``). The form posts
``description`` with every plan field to ``POST /plans/describe``.
"""

import logging
from datetime import date
from typing import Any

import pytest
from sqlalchemy import text

from mealie_manager.clock import FixedClock
from tests.acceptance.helpers import Page, link_provider, page
from tests.acceptance.preference_helpers import ALL_PREFERENCES, plan_data

FILLED = "Filled in from your description. Check the settings, then make the plan."
LEFT_OUT = FILLED + " Some of it isn't supported yet and was left out."
FAILED = "Couldn't read the description. Set the plan up below."
HINT = "Link an AI provider to describe a plan in words"
WORDS = "plan all my lunches this week, prioritise low cal, high protein, and low cost"
SECRET = "zebra-quartz-7731"


@pytest.fixture
def clock() -> FixedClock:
    """Monday 2026-12-28, the PRD's "today"."""
    return FixedClock(date(2026, 12, 28))


def _fill(client: Any, description: str = WORDS, htmx: bool = True, **fields: Any) -> Any:
    before: dict[str, Any] = {"start": "2027-01-05", "days": 4, "people": 3, **fields}
    data = {**plan_data(**before), "description": description}
    headers = {"HX-Request": "true"} if htmx else {}
    return client.post("/plans/describe", data=data, headers=headers)


def _form(doc: Page) -> dict[str, Any]:
    def checked(name: str) -> list[str]:
        return [e.get("value") for e in doc.named("input", name) if "checked" in e.attrs]

    return {
        "start": doc.named("input", "start")[0].get("value"),
        "days": doc.named("input", "days")[0].get("value"),
        "people": doc.named("input", "people")[0].get("value"),
        "meals": checked("meals"),
        "leftovers": checked("leftovers"),
        "preferences": checked("preferences"),
    }


UNCHANGED = {
    "start": "2027-01-05",
    "days": "4",
    "people": "3",
    "meals": ["dinner"],
    "leftovers": ["none"],
    "preferences": [],
}


@pytest.mark.skip(reason="pending: F81 describe the plan")
@pytest.mark.parametrize("htmx", [True, False])
def test_f81_the_description_fills_the_form(logged_in_client, fake_describer, htmx):
    """PRD N3: today is Monday `2026-12-28` and the fake AI answers start `2026-12-28`, 7 days,
    meals lunch and all three preferences → the form shows them, people and leftovers unchanged,
    and the first message. Without JavaScript it is a plain form post."""
    link_provider(logged_in_client)
    fake_describer.answer(
        {
            "start": "2026-12-28",
            "days": 7,
            "meals": ["lunch"],
            "lower_calorie": True,
            "higher_protein": True,
            "lower_cost": True,
        }
    )

    response = _fill(logged_in_client, htmx=htmx)

    doc = page(response)
    assert _form(doc) == {
        **UNCHANGED,
        "start": "2026-12-28",
        "days": "7",
        "meals": ["lunch"],
        "preferences": list(ALL_PREFERENCES),
    }
    assert doc.text("describe-status") == FILLED
    box = doc.one("plan-description")
    assert (box.text or box.attrs.get("value")) == WORDS
    (call,) = fake_describer.calls
    assert (call.description, call.today) == (WORDS, date(2026, 12, 28))
    assert not page(logged_in_client.get("/plans")).has("plan-list")


@pytest.mark.skip(reason="pending: F81 describe the plan")
def test_f81_next_days_lunch_stays_while_lunch_is_a_meal(logged_in_client, fake_describer):
    """PRD N3: "next day's lunch" was the leftovers choice before → lunch is still one of the
    meals, so it stays selected."""
    link_provider(logged_in_client)
    fake_describer.answer({"meals": ["lunch"]})

    response = _fill(logged_in_client, meals=["lunch", "dinner"], leftovers="next_day_lunch")

    assert _form(page(response))["leftovers"] == ["next_day_lunch"]
    assert page(response).text("describe-status") == FILLED


@pytest.mark.skip(reason="pending: F81 describe the plan")
@pytest.mark.parametrize(("leftovers_from_ai", "message"), [(False, FILLED), (True, LEFT_OUT)])
def test_f81_next_days_lunch_needs_lunch(
    logged_in_client, fake_describer, leftovers_from_ai, message
):
    """Intake reading of N3 and F03: without lunch, leftovers falls back to "none"; it counts as
    left out only when the AI gave both."""
    link_provider(logged_in_client)
    given: dict[str, Any] = {"meals": ["dinner"]}
    if leftovers_from_ai:
        given["leftovers"] = "next_day_lunch"
    fake_describer.answer(given)

    response = _fill(logged_in_client, meals=["lunch"], leftovers="next_day_lunch")

    assert _form(page(response))["leftovers"] == ["none"]
    assert page(response).text("describe-status") == message


@pytest.mark.skip(reason="pending: F81 describe the plan")
@pytest.mark.parametrize(
    "settings",
    [
        {"days": 20},
        {"people": 13},
        {"meals": []},
        {"leftovers": "freeze them"},
        {"start": "next week"},
    ],
)
def test_f81_a_value_outside_the_limits_is_left_out(logged_in_client, fake_describer, settings):
    """PRD N3: the fake AI answers days `20` → the days field keeps its value and the message
    ends with "Some of it isn't supported yet and was left out." """
    link_provider(logged_in_client)
    fake_describer.answer(settings)

    response = _fill(logged_in_client)

    assert _form(page(response)) == UNCHANGED
    assert page(response).text("describe-status") == LEFT_OUT


@pytest.mark.skip(reason="pending: F81 describe the plan")
def test_f81_something_else_asked_for_is_reported(logged_in_client, fake_describer):
    """PRD N3: "5 dinners, vegetarian" → days 5, only Dinner ticked, and the message ends with
    "Some of it isn't supported yet and was left out." """
    link_provider(logged_in_client)
    fake_describer.answer({"days": 5, "meals": ["dinner"]}, unsupported=True)

    response = _fill(logged_in_client, "5 dinners, vegetarian", meals=["lunch"])

    assert _form(page(response))["days"] == "5"
    assert _form(page(response))["meals"] == ["dinner"]
    assert page(response).text("describe-status") == LEFT_OUT


@pytest.mark.skip(reason="pending: F81 describe the plan")
def test_f81_a_provider_error_leaves_the_form_alone(logged_in_client, fake_describer):
    """PRD N3: the provider returns an error → "Couldn't read the description. Set the plan up
    below.", and the form is as it was."""
    link_provider(logged_in_client)
    fake_describer.fail = True

    response = _fill(logged_in_client)

    assert _form(page(response)) == UNCHANGED
    assert page(response).text("describe-status") == FAILED


@pytest.mark.skip(reason="pending: F81 describe the plan")
def test_f81_without_a_provider_the_box_is_disabled(logged_in_client, fake_describer):
    """PRD N3: no provider linked → the box and button are disabled, and the hint is shown."""
    response = logged_in_client.get("/")

    doc = page(response)
    assert doc.one("plan-description").disabled
    assert doc.one("describe-fill").disabled
    assert doc.text("describe-hint") == HINT
    assert fake_describer.calls == []


@pytest.mark.skip(reason="pending: F81 describe the plan")
def test_f81_the_description_is_at_most_500_characters(logged_in_client, fake_describer):
    """PRD N3: the description is at most 500 characters."""
    link_provider(logged_in_client)
    fake_describer.answer({})

    _fill(logged_in_client, "a" * 600)

    assert fake_describer.calls[0].description == "a" * 500


@pytest.mark.skip(reason="pending: F81 describe the plan")
@pytest.mark.parametrize("fail", [False, True])
def test_f81_the_description_is_never_stored_or_logged(
    app, logged_in_client, fake_describer, caplog, fail
):
    """PRD N3: after Fill in, the database and the logs hold no part of the description's
    text."""
    link_provider(logged_in_client)
    fake_describer.answer({"days": 5})
    fake_describer.fail = fail
    caplog.set_level(logging.DEBUG)

    _fill(logged_in_client, f"five dinners {SECRET}")

    assert fake_describer.calls
    assert SECRET not in caplog.text
    with app.state.session_factory() as session:
        tables = [
            row[0]
            for row in session.execute(text("select name from sqlite_master where type = 'table'"))
        ]
        stored = " ".join(
            str(row)
            for table in tables
            for row in session.execute(text(f'select * from "{table}"'))  # noqa: S608
        )
    assert SECRET not in stored
