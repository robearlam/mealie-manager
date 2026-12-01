"""Change PRD 002, feature 4: servings line on every recipe slot."""

import pytest

from tests.acceptance.helpers import kind, page, post_plan, slot, slots

MONDAY = "2026-11-30"


@pytest.mark.skip(reason="pending: F16 servings line")
def test_f16_slot_shows_serves_and_cooking_for(logged_in_client, fake_mealie):
    """PRD change F4: people=2 with a recipe of servings=4 → the slot shows
    `serves 4 · cooking for 2`, and no slot-note (serves is not less than people)."""
    fake_mealie.add_recipe("Big stew", ["beef", "carrot"], servings=4)

    response = post_plan(logged_in_client, start=MONDAY, days=1, people=2)

    doc = page(response)
    assert "serves 4 · cooking for 2" in slot(doc, MONDAY).text
    assert doc.all("slot-note") == []


@pytest.mark.skip(reason="pending: F16 servings line")
def test_f16_recipe_without_servings_shows_only_cooking_for(logged_in_client, fake_mealie):
    """PRD change F4: a recipe with no servings in Mealie → `cooking for 2`."""
    fake_mealie.add_recipe("Mystery bake", ["flour", "egg"], servings=None)

    response = post_plan(logged_in_client, start=MONDAY, days=1, people=2)

    text = slot(page(response), MONDAY).text
    assert "cooking for 2" in text
    assert "serves" not in text


@pytest.mark.skip(reason="pending: F16 servings line")
def test_f16_existing_slot_note_is_kept_beside_the_new_line(logged_in_client, fake_mealie):
    """PRD change F4: the "serves 2, cooking for 4" note keeps its slot-note test id and
    text; the new line is shown as well."""
    fake_mealie.add_recipe("Small pie", ["flour", "apple"], servings=2)

    response = post_plan(logged_in_client, start=MONDAY, days=1, people=4)

    doc = page(response)
    assert [element.text for element in doc.all("slot-note")] == ["serves 2, cooking for 4"]
    assert "serves 2 · cooking for 4" in slot(doc, MONDAY).text


@pytest.mark.skip(reason="pending: F16 servings line")
def test_f16_every_recipe_slot_has_the_line_but_leftover_slots_keep_their_text(
    logged_in_client, fake_mealie
):
    """PRD change F4 and intake conflict 1: every recipe slot shows the line; a leftover slot
    keeps the literal `Leftovers: <name>`."""
    fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client, start=MONDAY, days=3, people=2, leftovers="same_meal", seed=3
    )

    found = slots(page(response))
    recipe_slots = [element for element in found.values() if kind(element) == "recipe"]
    leftover_slots = [element for element in found.values() if kind(element) == "leftover"]
    assert recipe_slots
    assert leftover_slots
    assert all("cooking for 2" in element.text for element in recipe_slots)
    assert all("Leftovers: Monday stew" in element.text for element in leftover_slots)
