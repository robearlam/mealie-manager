"""PRD feature 9: never invent recipes (library planning)."""

import pytest

from tests.acceptance.helpers import kind, page, plan_id, post_plan, recipe_id, slots


@pytest.mark.skip(reason="pending: F09 never invent recipes")
def test_f09_every_planned_recipe_has_a_mealie_id(logged_in_client, fake_mealie):
    """PRD F09: every recipe in a generated plan has a Mealie `id`."""
    for index in range(4):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}", "rice"])

    response = post_plan(logged_in_client, days=4)

    known = {recipe.id for recipe in fake_mealie.recipes}
    cooked = [element for element in slots(page(response)).values() if kind(element) == "recipe"]
    assert len(cooked) == 4
    assert {recipe_id(element) for element in cooked} <= known


@pytest.mark.skip(reason="pending: F09 never invent recipes")
def test_f09_saved_entries_only_reference_existing_recipes(logged_in_client, fake_mealie):
    """PRD F09: nothing in a saved plan refers to a recipe that is not in Mealie."""
    for index in range(3):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])
    created = post_plan(logged_in_client, days=3)

    logged_in_client.post(f"/plans/{plan_id(created)}/save")

    known = {recipe.id for recipe in fake_mealie.recipes}
    assert len(fake_mealie.mealplans) == 3
    assert all(entry.recipe_id in known for entry in fake_mealie.mealplans)
    assert len(fake_mealie.recipes) == 3
