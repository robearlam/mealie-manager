"""PRD feature 4: plan generation with shared ingredients."""

from typing import Any

import pytest

from tests.acceptance.helpers import kind, page, post_plan, slots

CHICKEN_STIR_FRY = "Chicken stir-fry"
CHICKEN_FAJITAS = "Chicken fajitas"
BEEF_LASAGNE = "Beef lasagne"
PEPPER_FRIED_RICE = "Pepper fried rice"


def _example_library(fake_mealie: Any, extra: tuple[str, ...] | list[str] = ()) -> dict[str, str]:
    ids = {}
    library = {
        CHICKEN_STIR_FRY: ["chicken", "peppers", "rice", "soy sauce"],
        CHICKEN_FAJITAS: ["chicken", "peppers", "tortillas", "onion"],
        BEEF_LASAGNE: ["beef mince", "pasta sheets", "tomato", "cheese"],
        PEPPER_FRIED_RICE: ["rice", "peppers", "egg", "soy sauce"],
    }
    for name, ingredients in library.items():
        ids[name] = fake_mealie.add_recipe(name, [*ingredients, *extra]).id
    return {recipe_id: name for name, recipe_id in ids.items()}


def _planned_names(response: Any, names_by_id: dict[str, str]) -> set[str]:
    doc = page(response)
    return {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(doc).values()
        if kind(element) == "recipe"
    }


@pytest.mark.skip(reason="pending: F04 shared ingredients")
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_f04_two_dinners_choose_overlapping_recipes(logged_in_client, fake_mealie, seed):
    """PRD F04: 2 dinners, 2 people, no leftovers → A + D or A + B (5 distinct ingredients),
    never anything with C (8 distinct). The seed decides between the tie."""
    names_by_id = _example_library(fake_mealie)

    response = post_plan(logged_in_client, start="2026-12-01", days=2, people=2, seed=seed)

    assert _planned_names(response, names_by_id) in (
        {CHICKEN_STIR_FRY, PEPPER_FRIED_RICE},
        {CHICKEN_STIR_FRY, CHICKEN_FAJITAS},
    )


@pytest.mark.skip(reason="pending: F04 shared ingredients")
def test_f04_same_seed_gives_same_plan(logged_in_client, fake_mealie):
    """PRD F04: ties are broken at random, using a seed so the result can be repeated."""
    names_by_id = _example_library(fake_mealie)

    first = post_plan(logged_in_client, days=2, seed=7)
    second = post_plan(logged_in_client, days=2, seed=7)

    assert _planned_names(first, names_by_id) == _planned_names(second, names_by_id)


@pytest.mark.skip(reason="pending: F04 shared ingredients")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f04_three_dinners_choose_a_b_and_d(logged_in_client, fake_mealie, seed):
    """PRD F04: 3 dinners from the same library → A, B and D (7 distinct), not any set that
    includes C."""
    names_by_id = _example_library(fake_mealie)

    response = post_plan(logged_in_client, days=3, people=2, seed=seed)

    assert _planned_names(response, names_by_id) == {
        CHICKEN_STIR_FRY,
        CHICKEN_FAJITAS,
        PEPPER_FRIED_RICE,
    }


@pytest.mark.skip(reason="pending: F04 shared ingredients")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f04_staples_are_not_counted(logged_in_client, fake_mealie, seed):
    """PRD F04: `salt` in every recipe → it is not counted and does not affect the choice."""
    names_by_id = _example_library(fake_mealie, extra=["salt"])

    response = post_plan(logged_in_client, days=2, people=2, seed=seed)

    assert _planned_names(response, names_by_id) in (
        {CHICKEN_STIR_FRY, PEPPER_FRIED_RICE},
        {CHICKEN_STIR_FRY, CHICKEN_FAJITAS},
    )


@pytest.mark.skip(reason="pending: F04 shared ingredients")
def test_f04_planning_works_without_an_llm(logged_in_client, fake_mealie):
    """PRD F04: planning works without an LLM (no provider is linked in this test)."""
    _example_library(fake_mealie)

    response = post_plan(logged_in_client, days=2)

    assert response.status_code == 200
    assert len(slots(page(response))) == 2
