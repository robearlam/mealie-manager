"""Change PRD 014, C1: the plan form's preferences, stored with the plan."""

from typing import Any

import pytest

from tests.acceptance.helpers import link_provider, page, plan_id
from tests.acceptance.preference_helpers import (
    ALL_PREFERENCES,
    HIGHER_PROTEIN,
    LOWER_CALORIE,
    LOWER_COST,
    make_plan,
    planned,
    preference_library,
)

COST_HINT = "Link an AI provider to plan by cost"
BOTH = "Lower calorie · Higher protein"


def _boxes(response: Any) -> dict[str, Any]:
    return {box.get("value"): box for box in page(response).named("input", "preferences")}


@pytest.mark.skip(reason="pending: F75 plan preferences")
def test_f75_three_unticked_checkboxes_and_cost_needs_a_provider(logged_in_client):
    """PRD C1: a Preferences group with three checkboxes, unticked by default; no provider linked
    → "Lower cost" is disabled and the hint is shown; the other two can be ticked."""
    response = logged_in_client.get("/")

    boxes = _boxes(response)
    assert set(boxes) == set(ALL_PREFERENCES)
    assert all(box.attrs.get("type") == "checkbox" for box in boxes.values())
    assert not any("checked" in box.attrs for box in boxes.values())
    assert boxes[LOWER_COST].disabled
    assert not boxes[LOWER_CALORIE].disabled
    assert not boxes[HIGHER_PROTEIN].disabled
    assert page(response).text("cost-hint") == COST_HINT


@pytest.mark.skip(reason="pending: F75 plan preferences")
def test_f75_a_linked_provider_enables_lower_cost(logged_in_client):
    """PRD C1: "Lower cost" needs an AI provider with a model chosen."""
    link_provider(logged_in_client)

    response = logged_in_client.get("/")

    assert not _boxes(response)[LOWER_COST].disabled
    assert not page(response).has("cost-hint")


@pytest.mark.skip(reason="pending: F75 plan preferences")
def test_f75_ticks_survive_the_form_re_rendering(logged_in_client):
    """PRD C1: any combination can be ticked, and a change elsewhere keeps the ticks."""
    response = logged_in_client.get(
        "/?start=2026-12-01&days=3&people=2&meals=lunch&leftovers=none"
        "&preferences=lower_calorie&preferences=higher_protein"
    )

    ticked = {value for value, box in _boxes(response).items() if "checked" in box.attrs}
    assert ticked == {LOWER_CALORIE, HIGHER_PROTEIN}


@pytest.mark.skip(reason="pending: F75 plan preferences")
def test_f75_the_plan_stores_and_shows_its_preferences_and_regenerate_keeps_them(
    logged_in_client, fake_mealie
):
    """PRD C1: the plan page shows `Lower calorie · Higher protein` next to the plan's dates, and
    Regenerate makes another plan with the same two preferences."""
    preference_library(fake_mealie)
    made = make_plan(logged_in_client, days=2, preferences=(LOWER_CALORIE, HIGHER_PROTEIN))

    shown = logged_in_client.get(f"/plans/{plan_id(made)}")
    regenerated = logged_in_client.post(f"/plans/{plan_id(made)}/regenerate")

    assert page(made).text("plan-preferences") == BOTH
    assert page(shown).text("plan-preferences") == BOTH
    assert page(regenerated).text("plan-preferences") == BOTH


@pytest.mark.skip(reason="pending: F75 plan preferences")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f75_nothing_ticked_plans_as_before(logged_in_client, fake_mealie, seed):
    """PRD C1: nothing ticked → the plan is made exactly as today (most ingredient reuse)."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, days=2, seed=seed)

    assert planned(fake_mealie, response) == ["Chicken salad", "Chicken wrap"]
    assert not page(response).has("plan-preferences")


@pytest.mark.skip(reason="pending: F75 plan preferences")
def test_f75_lower_cost_posted_without_a_provider_is_ignored(logged_in_client, fake_mealie):
    """Intake assumption: a posted "Lower cost" with no provider is ignored on Make plan."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, preferences=(LOWER_CALORIE, LOWER_COST))

    assert page(response).text("plan-preferences") == "Lower calorie"
