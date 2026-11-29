"""PRD feature 3: plan configuration."""

from datetime import date, timedelta
from typing import Any

import pytest

from tests.acceptance.helpers import page, post_plan, slots


def _library(fake_mealie: Any, count: int) -> None:
    for index in range(count):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])


@pytest.mark.skip(reason="pending: F03 plan configuration")
def test_f03_default_start_is_tomorrow(logged_in_client, clock):
    """PRD F03: the start date defaults to tomorrow (clock is 2026-11-30)."""
    form = page(logged_in_client.get("/"))

    starts = form.named("input", "start")
    assert starts
    assert starts[0].get("value") == "2026-12-01"


@pytest.mark.skip(reason="pending: F03 plan configuration")
def test_f03_five_days_of_dinner_make_five_slots(logged_in_client, fake_mealie):
    """PRD F03: days=5, start=2026-12-01, people=2, meals=[dinner] → 5 dinner slots,
    2026-12-01 to 2026-12-05."""
    _library(fake_mealie, 5)

    response = post_plan(logged_in_client, start="2026-12-01", days=5, people=2, meals=["dinner"])

    assert response.status_code == 200
    assert set(slots(page(response))) == {
        (date(2026, 12, 1) + timedelta(days=offset), "dinner") for offset in range(5)
    }


@pytest.mark.skip(reason="pending: F03 plan configuration")
def test_f03_three_days_of_two_meals_make_six_slots(logged_in_client, fake_mealie):
    """PRD F03: days=3, people=4, meals=[breakfast, dinner] → 6 slots."""
    _library(fake_mealie, 6)

    response = post_plan(logged_in_client, days=3, people=4, meals=["breakfast", "dinner"])

    found = slots(page(response))
    assert len(found) == 6
    assert {meal for _, meal in found} == {"breakfast", "dinner"}


@pytest.mark.skip(reason="pending: F03 plan configuration")
def test_f03_no_meals_is_refused(logged_in_client):
    """PRD F03: meals=[] → the form refuses with `Choose at least one meal`."""
    response = post_plan(logged_in_client, meals=[])

    assert response.status_code == 422
    assert page(response).text("error-meals") == "Choose at least one meal"


@pytest.mark.skip(reason="pending: F03 plan configuration")
def test_f03_next_day_lunch_is_disabled_without_lunch(logged_in_client):
    """PRD F03: dinner only, and the user tries to pick "next day's lunch" → that option is
    disabled."""
    form = page(logged_in_client.get("/", params={"meals": "dinner"}))

    options = [
        element
        for element in form.named("input", "leftovers")
        if element.attrs.get("value") == "next_day_lunch"
    ]
    assert len(options) == 1
    assert options[0].disabled

    with_lunch = page(logged_in_client.get("/", params={"meals": ["lunch", "dinner"]}))
    enabled = [
        element
        for element in with_lunch.named("input", "leftovers")
        if element.attrs.get("value") == "next_day_lunch"
    ]
    assert len(enabled) == 1
    assert not enabled[0].disabled
