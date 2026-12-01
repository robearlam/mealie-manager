"""Change PRD 002, feature 3: shared-ingredient chips."""

import re
from typing import Any

import pytest

from tests.acceptance.helpers import page, post_plan

_CHIP = re.compile(r"^shared-")
TIMES = chr(0x00D7)


def _library(fake_mealie: Any, extra: list[str] | None = None) -> None:
    """Only A and D, so a 2-dinner plan picks both whatever the seed."""
    fake_mealie.add_recipe(
        "Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce", *(extra or [])]
    )
    fake_mealie.add_recipe(
        "Pepper fried rice", ["rice", "peppers", "egg", "soy sauce", *(extra or [])]
    )


@pytest.mark.skip(reason="pending: F15 shared-ingredient chips")
def test_f15_shared_ingredients_get_chips_with_counts(logged_in_client, fake_mealie):
    """PRD change F3: slot A shows peppers x2, rice x2 and soy sauce x2 (the times sign is
    U+00D7) and no chip for chicken. Both cooked meals use the three shared ingredients, so each
    chip shows on both slots."""
    _library(fake_mealie)

    response = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    doc = page(response)
    for name in ("peppers", "rice", "soy sauce"):
        chips = doc.all(f"shared-{name}")
        assert len(chips) == 2, name
        assert {chip.text for chip in chips} == {f"{name} {TIMES}2"}
    assert doc.all("shared-chicken") == []
    assert doc.all("shared-egg") == []


@pytest.mark.skip(reason="pending: F15 shared-ingredient chips")
def test_f15_a_recipe_that_shares_nothing_shows_no_chips(logged_in_client, fake_mealie):
    """PRD change F3: a recipe that shares nothing shows no chips."""
    fake_mealie.add_recipe("Beef lasagne", ["beef mince", "pasta sheets", "tomato", "cheese"])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])

    response = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    assert page(response).matching(_CHIP) == []


@pytest.mark.skip(reason="pending: F15 shared-ingredient chips")
def test_f15_staples_never_get_a_chip(logged_in_client, fake_mealie):
    """PRD change F3: staples (salt, olive oil...) never get a chip, even when every cooked
    meal uses them."""
    _library(fake_mealie, extra=["salt", "olive oil"])

    response = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    doc = page(response)
    assert doc.all("shared-salt") == []
    assert doc.all("shared-olive oil") == []
    assert doc.all("shared-peppers") != []


@pytest.mark.skip(reason="pending: F15 shared-ingredient chips")
def test_f15_a_leftover_slot_is_not_a_second_cooked_meal(logged_in_client, fake_mealie):
    """Intake assumption: cooked meals are recipe slots only, so a leftover of a recipe does
    not make its ingredients shared."""
    fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client, start="2026-11-30", days=3, people=2, leftovers="same_meal", seed=3
    )

    assert page(response).matching(_CHIP) == []
