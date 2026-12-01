"""Change PRD 003, C5: the planner maximises ingredient reuse, weighted towards perishables.

Contract: ``fake_classifier.label(substring, canonical, perishable)`` scripts every ingredient key
containing ``substring``; an unscripted key is its own canonical name and not perishable.
"""

from collections.abc import Sequence
from typing import Any

import pytest

from tests.acceptance.helpers import kind, link_provider, page, post_plan, slots

A = "Chicken stir-fry"
B = "Chicken fajitas"
C = "Beef lasagne"
D = "Pepper fried rice"


def _example_library(fake_mealie: Any, extra: Sequence[str] = ()) -> None:
    library = {
        A: ["chicken", "peppers", "rice", "soy sauce"],
        B: ["chicken", "peppers", "tortillas", "onion"],
        C: ["beef mince", "pasta sheets", "tomato", "cheese"],
        D: ["rice", "peppers", "egg", "soy sauce"],
    }
    for name, ingredients in library.items():
        fake_mealie.add_recipe(name, [*ingredients, *extra])


def _planned(fake_mealie: Any, response: Any) -> set[str]:
    names_by_id = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    return {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    }


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_f23_two_dinners_without_ai_choose_a_and_d(logged_in_client, fake_mealie, seed):
    """PRD C5 (no AI, weight 1): 2 dinners → A + D (reuse 3: peppers, rice, soy sauce), beating
    A + B (reuse 2: chicken, peppers). The seed no longer decides."""
    _example_library(fake_mealie)

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert _planned(fake_mealie, response) == {A, D}


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f23_three_dinners_choose_a_b_and_d(logged_in_client, fake_mealie, seed):
    """PRD C5: 3 dinners → A, B and D, as today."""
    _example_library(fake_mealie)

    response = post_plan(logged_in_client, days=3, seed=seed)

    assert _planned(fake_mealie, response) == {A, B, D}


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f23_staples_are_not_counted(logged_in_client, fake_mealie, seed):
    """PRD C5: `salt` in every recipe → not counted, as today."""
    _example_library(fake_mealie, extra=["salt"])

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert _planned(fake_mealie, response) == {A, D}


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6])
def test_f23_two_dinners_with_perishables_tie_between_a_d_and_a_b(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C5 (AI linked, chicken and peppers perishable): 2 dinners → A + D scores 2 + 1 + 1 =
    4 and A + B scores 2 + 2 = 4. They tie, and the seed decides. Never C."""
    _example_library(fake_mealie)
    fake_classifier.label("chicken", "chicken", perishable=True)
    fake_classifier.label("peppers", "peppers", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert _planned(fake_mealie, response) in ({A, D}, {A, B})


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f23_three_dinners_with_perishables_never_include_c(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C5 (AI linked): 3 dinners → A, B and D (8), never a set with C."""
    _example_library(fake_mealie)
    fake_classifier.label("chicken", "chicken", perishable=True)
    fake_classifier.label("peppers", "peppers", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=3, seed=seed)

    assert _planned(fake_mealie, response) == {A, B, D}


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_f23_canonical_names_match_unparsed_ingredients(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C5: recipe E lists `2 chicken breasts, diced` and recipe F lists `chicken breast`
    (both unparsed); the mocked classifier maps both to `chicken breast` (perishable) → E and F
    share it, and a 2-dinner plan picks E + F over a recipe sharing nothing."""
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])
    fake_mealie.add_recipe("Recipe G", ["lentils", "carrot"])
    fake_mealie.add_recipe("Recipe H", ["tofu", "noodles"])
    fake_classifier.label("chicken breast", "chicken breast", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert _planned(fake_mealie, response) == {"Recipe E", "Recipe F"}


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f23_without_ai_unparsed_variants_do_not_match(logged_in_client, fake_mealie, seed):
    """PRD C5: with no AI, keys not yet classified are compared as today (Mealie's parsed food
    name, otherwise the cleaned text), so E and F gain no reuse from `chicken breast`; the
    planner still returns two recipes with no empty slot."""
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])
    fake_mealie.add_recipe("Recipe G", ["lentils", "carrot"])

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert len(_planned(fake_mealie, response)) == 2


@pytest.mark.skip(reason="pending: F23 reuse planning")
@pytest.mark.parametrize("seed", [1, 2, 3])
def test_f23_large_overlap_beats_small_recipes(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C5: recipes X (10 ingredients) and Y (12 ingredients) share 4 perishables, while P
    and Q (3 ingredients each) share nothing → a 2-dinner plan picks X + Y (reuse 8) over P + Q
    (reuse 0). The number of distinct ingredients no longer matters."""
    shared = ["salmon", "spinach", "cream", "dill"]
    fake_mealie.add_recipe("X", [*shared, *[f"x pantry {i}" for i in range(6)]])
    fake_mealie.add_recipe("Y", [*shared, *[f"y pantry {i}" for i in range(8)]])
    fake_mealie.add_recipe("P", ["p1", "p2", "p3"])
    fake_mealie.add_recipe("Q", ["q1", "q2", "q3"])
    for name in shared:
        fake_classifier.label(name, name, perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, seed=seed)

    assert _planned(fake_mealie, response) == {"X", "Y"}


@pytest.mark.skip(reason="pending: F23 reuse planning")
def test_f23_leftover_slots_are_not_cooked_recipes(logged_in_client, fake_mealie):
    """PRD C5: leftover slots are not cooked recipes, so they add nothing to the reuse score;
    4 dinners for 2 people from 4-serving recipes cook 2 recipes (A + D) and 2 leftover
    slots."""
    library = {
        A: ["chicken", "peppers", "rice", "soy sauce"],
        B: ["chicken", "peppers", "tortillas", "onion"],
        C: ["beef mince", "pasta sheets", "tomato", "cheese"],
        D: ["rice", "peppers", "egg", "soy sauce"],
    }
    for name, ingredients in library.items():
        fake_mealie.add_recipe(name, ingredients, servings=4)

    response = post_plan(logged_in_client, days=4, people=2, leftovers="same_meal", seed=1)

    found = slots(page(response)).values()
    assert sum(1 for e in found if kind(e) == "recipe") == 2
    assert sum(1 for e in found if kind(e) == "leftover") == 2
    assert _planned(fake_mealie, response) == {A, D}
