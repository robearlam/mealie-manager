"""PRD feature 5: leftovers."""

from datetime import timedelta

import pytest

from tests.acceptance.helpers import kind, page, post_plan, recipe_id, slot, slots

MONDAY = "2026-11-30"
TUESDAY = "2026-12-01"
WEDNESDAY = "2026-12-02"


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_next_day_lunch_takes_monday_dinner_leftovers(logged_in_client, fake_mealie):
    """PRD F05: people=2, leftovers=next_day_lunch, meals=[lunch, dinner], Monday dinner
    servings=4 → Tuesday lunch is "Leftovers: <Monday dinner>"."""
    fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client,
        start=MONDAY,
        days=2,
        people=2,
        meals=["lunch", "dinner"],
        leftovers="next_day_lunch",
    )

    doc = page(response)
    tuesday_lunch = slot(doc, TUESDAY, "lunch")
    assert kind(tuesday_lunch) == "leftover"
    assert "Leftovers: Monday stew" in tuesday_lunch.text
    monday = [slot(doc, MONDAY, "lunch"), slot(doc, MONDAY, "dinner")]
    assert any("Monday stew" in element.text and kind(element) == "recipe" for element in monday)


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_same_meal_next_day_then_a_new_recipe(logged_in_client, fake_mealie):
    """PRD F05: people=2, leftovers=same_meal, meals=[dinner], Monday dinner servings=4 →
    Tuesday dinner is leftovers, and Wednesday dinner is a new recipe."""
    stew = fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client, start=MONDAY, days=3, people=2, leftovers="same_meal", seed=3
    )

    found = slots(page(response))
    cooked_stew = [
        day
        for (day, _), element in found.items()
        if kind(element) == "recipe" and recipe_id(element) == stew.id
    ]
    assert len(cooked_stew) == 1
    next_day = cooked_stew[0] + timedelta(days=1)
    assert kind(found[(next_day, "dinner")]) == "leftover"
    assert "Leftovers: Monday stew" in found[(next_day, "dinner")].text
    after = cooked_stew[0] + timedelta(days=2)
    if (after, "dinner") in found:
        assert kind(found[(after, "dinner")]) == "recipe"
        assert recipe_id(found[(after, "dinner")]) != stew.id


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_surplus_portions_are_dropped(logged_in_client, fake_mealie):
    """PRD F05: people=2, leftovers=same_meal, Monday dinner servings=6 → Tuesday dinner is
    leftovers. The other 2 portions are dropped (not used on Wednesday)."""
    stew = fake_mealie.add_recipe("Big stew", ["beef", "carrot"], servings=6)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client, start=MONDAY, days=3, people=2, leftovers="same_meal", seed=3
    )

    found = slots(page(response))
    leftover_slots = [element for element in found.values() if kind(element) == "leftover"]
    assert len(leftover_slots) == 1
    assert "Leftovers: Big stew" in leftover_slots[0].text
    cooked = [element for element in found.values() if kind(element) == "recipe"]
    assert len(cooked) == 2
    assert sum(1 for element in cooked if recipe_id(element) == stew.id) == 1


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_no_leftovers_gives_every_slot_its_own_recipe(logged_in_client, fake_mealie):
    """PRD F05: leftovers=none → every slot gets its own recipe."""
    for name in ("Monday stew", "Big stew", "Tomato soup"):
        fake_mealie.add_recipe(name, [name.lower()], servings=6)

    response = post_plan(logged_in_client, start=MONDAY, days=3, people=2, leftovers="none")

    found = slots(page(response))
    assert all(kind(element) == "recipe" for element in found.values())
    assert len({recipe_id(element) for element in found.values()}) == 3


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_recipe_serving_fewer_than_people_has_no_leftovers(logged_in_client, fake_mealie):
    """PRD F05: people=4, recipe servings=2 → no leftovers; the plan shows the recipe with a
    "serves 2, cooking for 4" note."""
    fake_mealie.add_recipe("Small pie", ["flour", "apple"], servings=2)

    response = post_plan(logged_in_client, start=MONDAY, days=2, people=4, leftovers="same_meal")

    doc = page(response)
    assert all(kind(element) != "leftover" for element in slots(doc).values())
    assert any("serves 2, cooking for 4" in element.text for element in doc.all("slot-note"))


@pytest.mark.skip(reason="pending: F05 leftovers")
def test_f05_recipe_without_servings_leaves_no_leftovers(logged_in_client, fake_mealie):
    """PRD F05: a recipe with no servings value in Mealie is treated as serving exactly the
    number of people, so it leaves no leftovers."""
    fake_mealie.add_recipe("Mystery bake", ["flour", "egg"], servings=None)

    response = post_plan(logged_in_client, start=MONDAY, days=2, people=2, leftovers="same_meal")

    assert all(kind(element) != "leftover" for element in slots(page(response)).values())
