"""PRD feature 10: save the plan to Mealie."""

from datetime import date

import pytest

from tests.acceptance.helpers import page, plan_id, post_plan

DASH = chr(0x2013)


@pytest.mark.skip(reason="pending: F10 save plan")
def test_f10_saving_writes_entries_and_a_shopping_list(logged_in_client, fake_mealie):
    """PRD F10: saving a 5-dinner plan from 2026-12-01 with leftovers=none → 5 entries with
    entryType=dinner on 2026-12-01 to 2026-12-05, and a shopping list
    `Mealie Manager 2026-12-01<en dash>2026-12-05` with the ingredients of all 5 recipes."""
    recipes = [
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}", "rice"])
        for index in range(5)
    ]
    created = post_plan(
        logged_in_client, start="2026-12-01", days=5, people=2, meals=["dinner"], leftovers="none"
    )

    response = logged_in_client.post(f"/plans/{plan_id(created)}/save")

    assert response.status_code == 200
    assert len(fake_mealie.mealplans) == 5
    assert {entry.entry_type for entry in fake_mealie.mealplans} == {"dinner"}
    assert sorted(entry.date for entry in fake_mealie.mealplans) == [
        date(2026, 12, day) for day in range(1, 6)
    ]
    assert len(fake_mealie.shopping_lists) == 1
    shopping = fake_mealie.shopping_lists[0]
    assert shopping.name == f"Mealie Manager 2026-12-01{DASH}2026-12-05"
    assert sorted(shopping.recipe_ids) == sorted(recipe.id for recipe in recipes)


@pytest.mark.skip(reason="pending: F10 save plan")
def test_f10_leftover_slot_is_a_note_and_not_on_the_list_twice(logged_in_client, fake_mealie):
    """PRD F10: 2 people, Monday dinner serves 4, "same meal next day" → Tuesday's entry is a
    note "Leftovers: <recipe>", and that recipe's ingredients are on the shopping list once."""
    stew = fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    created = post_plan(
        logged_in_client,
        start="2026-11-30",
        days=2,
        people=2,
        meals=["dinner"],
        leftovers="same_meal",
    )

    logged_in_client.post(f"/plans/{plan_id(created)}/save")

    by_date = {entry.date: entry for entry in fake_mealie.mealplans}
    assert by_date[date(2026, 11, 30)].recipe_id == stew.id
    assert by_date[date(2026, 12, 1)].recipe_id is None
    assert by_date[date(2026, 12, 1)].title == "Leftovers: Monday stew"
    assert fake_mealie.shopping_lists[0].recipe_ids == [stew.id]


@pytest.mark.skip(reason="pending: F10 save plan")
def test_f10_partial_failure_reports_saved_and_failed_entries(logged_in_client, fake_mealie):
    """PRD F10: Mealie returns an error part-way through saving → the UI shows which entries
    were saved and which failed. No automatic rollback."""
    for index in range(3):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}"])
    created = post_plan(logged_in_client, start="2026-12-01", days=3)
    fake_mealie.fail_mealplan_on(date(2026, 12, 2), "dinner")

    response = logged_in_client.post(f"/plans/{plan_id(created)}/save")

    doc = page(response)
    assert "failed" in doc.text("save-result-2026-12-02-dinner").lower()
    assert "saved" in doc.text("save-result-2026-12-01-dinner").lower()
    assert "saved" in doc.text("save-result-2026-12-03-dinner").lower()
    assert {entry.date for entry in fake_mealie.mealplans} == {
        date(2026, 12, 1),
        date(2026, 12, 3),
    }
