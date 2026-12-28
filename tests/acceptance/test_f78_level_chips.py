"""Change PRD 014, N2: level chips and summary figures on the plan."""

from typing import Any

import pytest

from tests.acceptance.helpers import kind, page, slots
from tests.acceptance.preference_helpers import (
    HIGHER_PROTEIN,
    LOW_CAL,
    LOWER_CALORIE,
    chips,
    make_plan,
    preference_library,
    swap_to,
)

SUMMARIES = ("summary-lower-calorie", "summary-higher-protein", "summary-lower-cost")


def _by_recipe(response: Any) -> dict[str, str]:
    """Recipe name -> the day of its slot."""
    names = ("Chicken salad", "Chicken wrap", "Cheese toastie", "Lentil soup")
    return {
        name: day.isoformat()
        for (day, _), element in slots(page(response)).items()
        for name in names
        if name in element.text
    }


@pytest.mark.skip(reason="pending: F78 level chips")
def test_f78_each_slot_shows_a_chip_and_the_summary_counts_them(logged_in_client, fake_mealie):
    """PRD N2: the "Lower calorie" plan A + D → both slots show `Low calorie`, and the summary
    shows `2 of 2 meals low calorie`. Only ticked preferences get chips and figures."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE])

    assert list(chips(response).values()) == [{"calorie": "Low calorie"}] * 2
    doc = page(response)
    assert doc.text("summary-lower-calorie") == "2 of 2 meals low calorie"
    assert not doc.has("summary-higher-protein")
    assert not doc.has("summary-lower-cost")


@pytest.mark.skip(reason="pending: F78 level chips")
def test_f78_a_swap_refreshes_the_chip_and_the_figure(logged_in_client, fake_mealie):
    """PRD N2: swap D for C → C's slot shows `High calorie` and the summary shows `1 of 2 meals
    low calorie`."""
    library = preference_library(fake_mealie)
    made = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE])
    day = _by_recipe(made)["Lentil soup"]

    swapped = swap_to(logged_in_client, made, library["Cheese toastie"], day, "dinner")

    assert chips(swapped)[f"slot-{day}-dinner"] == {"calorie": "High calorie"}
    assert page(swapped).text("summary-lower-calorie") == "1 of 2 meals low calorie"


@pytest.mark.skip(reason="pending: F78 level chips")
def test_f78_two_preferences_give_two_chips_and_two_figures(logged_in_client, fake_mealie):
    """PRD N2: each recipe slot shows a chip for every preference ticked on the plan."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE, HIGHER_PROTEIN])

    day = _by_recipe(response)["Chicken wrap"]
    assert chips(response)[f"slot-{day}-dinner"] == {
        "calorie": "Medium calorie",
        "protein": "High protein",
    }
    assert page(response).text("summary-lower-calorie") == "1 of 2 meals low calorie"
    assert page(response).text("summary-higher-protein") == "2 of 2 meals high protein"


@pytest.mark.skip(reason="pending: F78 level chips")
def test_f78_leftover_slots_have_no_chips_and_are_not_counted(logged_in_client, fake_mealie):
    """PRD N2: leftover and empty slots show no chips, and M is the number of cooked slots."""
    fake_mealie.add_recipe("Big stew", ["beef", "carrot"], servings=8, calories=LOW_CAL)

    response = make_plan(
        logged_in_client, days=2, people=2, leftovers="same_meal", preferences=[LOWER_CALORIE]
    )

    kinds = {element.testid: kind(element) for element in slots(page(response)).values()}
    assert sorted(kinds.values()) == ["leftover", "recipe"]
    for testid, found in chips(response).items():
        assert bool(found) == (kinds[testid] == "recipe"), testid
    assert page(response).text("summary-lower-calorie") == "1 of 1 meals low calorie"


@pytest.mark.skip(reason="pending: F78 level chips")
def test_f78_no_preference_means_no_chips_and_no_figures(logged_in_client, fake_mealie):
    """PRD N2: a plan with no preferences → no level chips and no extra summary figures."""
    preference_library(fake_mealie)

    response = make_plan(logged_in_client, days=2)

    assert all(found == {} for found in chips(response).values())
    assert not any(page(response).has(name) for name in SUMMARIES)
