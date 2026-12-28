"""Change PRD 014, N1: calorie and protein levels from Mealie's nutrition figures.

Levels are seen as the chips of a plan with every preference ticked.
"""

import re
from typing import Any

import pytest

from tests.acceptance.preference_helpers import (
    HIGHER_PROTEIN,
    LOWER_CALORIE,
    make_plan,
    slot_chips,
)

BOTH = (LOWER_CALORIE, HIGHER_PROTEIN)
DETAIL = re.compile(r"^/api/recipes/[^/]+$")


def _chips_for(client: Any, fake_mealie: Any, **figures: str | None) -> dict[str, str]:
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"], **figures)
    return slot_chips(make_plan(client, preferences=BOTH))


def _detail_reads(fake_mealie: Any) -> int:
    return sum(
        1
        for request in fake_mealie.requests
        if request.method == "GET" and DETAIL.match(request.url.path)
    )


@pytest.mark.skip(reason="pending: F77 levels from Mealie")
def test_f77_figures_give_levels_that_are_not_estimates(logged_in_client, fake_mealie):
    """PRD N1: calories `350 kcal` and protein `32 g` → calorie low, protein high, neither marked
    as an estimate. Nothing is written back to Mealie."""
    found = _chips_for(logged_in_client, fake_mealie, calories="350 kcal", protein="32 g")

    assert found == {"calorie": "Low calorie", "protein": "High protein"}
    assert fake_mealie.writes == []


@pytest.mark.skip(reason="pending: F77 levels from Mealie")
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("400", "Low calorie"),
        ("401", "Medium calorie"),
        ("650", "Medium calorie"),
        ("651", "High calorie"),
        ("412", "Medium calorie"),
        ("412 kcal", "Medium calorie"),
        ("1,200 kcal", "High calorie"),
    ],
)
def test_f77_calorie_thresholds(logged_in_client, fake_mealie, value, expected):
    """PRD N1: calories `400` → low; `401` → medium; `650` → medium; `651` → high. The first
    number in the value is used."""
    found = _chips_for(logged_in_client, fake_mealie, calories=value)

    assert found == {"calorie": expected}


@pytest.mark.skip(reason="pending: F77 levels from Mealie")
@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("25 g", "High protein"),
        ("24.9 g", "Medium protein"),
        ("10 g", "Medium protein"),
        ("9 g", "Low protein"),
        ("31.5 g", "High protein"),
    ],
)
def test_f77_protein_thresholds(logged_in_client, fake_mealie, value, expected):
    """PRD N1: protein `25 g` → high; `24.9 g` → medium; `10 g` → medium; `9 g` → low."""
    found = _chips_for(logged_in_client, fake_mealie, protein=value)

    assert found == {"protein": expected}


@pytest.mark.skip(reason="pending: F77 levels from Mealie")
def test_f77_no_number_and_no_provider_means_not_known(logged_in_client, fake_mealie):
    """PRD N1: calories `n/a` and no protein value, no provider linked → calorie and protein not
    known."""
    found = _chips_for(logged_in_client, fake_mealie, calories="n/a")

    assert found == {}


@pytest.mark.skip(reason="pending: F77 levels from Mealie")
def test_f77_the_first_plan_after_the_upgrade_reads_every_recipe_once(
    logged_in_client, fake_mealie, reset_nutrition_reread
):
    """PRD N1: the first plan run after the upgrade reads every recipe from Mealie once to pick up
    its nutrition figures. Later runs read only recipes that changed."""
    salad = fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    make_plan(logged_in_client, days=2)
    salad.calories = "350 kcal"
    reset_nutrition_reread()
    before = _detail_reads(fake_mealie)

    first = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE])
    after_first = _detail_reads(fake_mealie)
    make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE], seed=2)

    assert after_first - before == 2
    assert _detail_reads(fake_mealie) == after_first
    assert "Low calorie" in first.text
