"""Change PRD 007, C4: imported recipes have their ingredients parsed.

Setup: an empty library, so each web suggestion fills a slot of the plan.

Contract for the delivering task (ADR-021), on ``fake_mealie``:
- ``parse_as(line, *, quantity, unit, food, note)`` scripts the parser's result for a line; the
  parser succeeds for every other line too, finding no food in it.
- ``fail_parser()`` makes the parser answer 500.
- ``food_names`` and ``unit_names`` list Mealie's foods and units; ``add_food(name)`` adds one.
- ``ingredient_lines(recipe)`` returns the recipe's stored lines in order, each with
  ``quantity``, ``unit`` (name or None), ``food`` (name or None) and ``note``.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    recipe_id,
    slot,
    suggestion_id,
    suggestions,
)

STEW = "https://www.bbcgoodfood.com/recipes/beef-stew"
PIE = "https://www.bbcgoodfood.com/recipes/beef-pie"
CHUCK = "1.2 kg chuck beef, cut into cubes"
MORE_CHUCK = "500 g Chuck Beef"
SEASONING = "salt and pepper to taste"
PLACED = "Imported Beef Stew and added it to 2026-12-01 dinner"
NOT_PARSED = "; its ingredients weren't parsed"


def _script(fake_mealie: Any) -> None:
    fake_mealie.parse_as(
        CHUCK, quantity=1.2, unit="kilogram", food="chuck beef", note="cut into cubes"
    )
    fake_mealie.parse_as(MORE_CHUCK, quantity=500, unit="gram", food="Chuck Beef", note="")


def _propose(client: Any, fake_finder: Any, *urls: str) -> tuple[int, list[int]]:
    """The plan id and the suggestion ids, one dinner per URL."""
    fake_finder.urls = list(urls)
    link_provider(client)
    response = post_plan(client, days=len(urls))
    cards = suggestions(page(response))
    keys = [suggestion_id(card) for url in urls for card in cards if url in card.text]
    assert len(keys) == len(urls)
    return plan_id(response), keys


def _approve(client: Any, key: int) -> Any:
    return page(client.post(f"/suggestions/{key}/approve"))


def _lowered(names: list[str]) -> list[str]:
    return [name.lower() for name in names]


@pytest.mark.skip(reason="pending: F53 parsed ingredients")
def test_f53_an_approved_recipe_is_parsed_and_missing_foods_are_created(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C4: approve "Beef Stew" with `1.2 kg chuck beef, cut into cubes` → Mealie gains the
    food "chuck beef", and the line has quantity 1.2, unit kilogram, that food and note "cut into
    cubes". A line with no food is saved with its text as the note."""
    _script(fake_mealie)
    add_page(fake_mealie, STEW, "Beef Stew", [CHUCK, SEASONING])
    _, (key,) = _propose(logged_in_client, fake_finder, STEW)
    assert fake_mealie.food_names == []

    done = _approve(logged_in_client, key)

    assert done.text("suggestion-status") == PLACED
    assert fake_mealie.food_names == ["chuck beef"]
    assert fake_mealie.unit_names == ["kilogram"]
    (imported,) = fake_mealie.recipes
    meat, seasoning = fake_mealie.ingredient_lines(imported)
    assert (meat.quantity, meat.unit, meat.food, meat.note) == (
        1.2,
        "kilogram",
        "chuck beef",
        "cut into cubes",
    )
    assert (seasoning.unit, seasoning.food, seasoning.note) == (None, None, SEASONING)


@pytest.mark.skip(reason="pending: F53 parsed ingredients")
def test_f53_an_existing_food_is_reused_whatever_its_case(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C4: approve a second recipe that also uses chuck beef → the existing food is reused,
    and no second one is created."""
    _script(fake_mealie)
    add_page(fake_mealie, STEW, "Beef Stew", [CHUCK])
    add_page(fake_mealie, PIE, "Beef Pie", [MORE_CHUCK])
    _, (stew, pie) = _propose(logged_in_client, fake_finder, STEW, PIE)

    _approve(logged_in_client, stew)
    _approve(logged_in_client, pie)

    assert _lowered(fake_mealie.food_names) == ["chuck beef"]
    second = next(recipe for recipe in fake_mealie.recipes if recipe.org_url == PIE)
    (line,) = fake_mealie.ingredient_lines(second)
    assert (line.quantity, line.unit, line.food) == (500, "gram", "chuck beef")


@pytest.mark.skip(reason="pending: F53 parsed ingredients")
def test_f53_a_parser_error_keeps_the_recipe_and_says_so(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C4: Mealie's parser returns an error → "Imported Beef Stew and added it to 2026-12-01
    dinner; its ingredients weren't parsed", and the recipe is in Mealie with its original
    lines."""
    add_page(fake_mealie, STEW, "Beef Stew", [CHUCK, SEASONING])
    fake_mealie.fail_parser()
    created, (key,) = _propose(logged_in_client, fake_finder, STEW)

    done = _approve(logged_in_client, key)

    assert done.text("suggestion-status") == PLACED + NOT_PARSED
    (imported,) = fake_mealie.recipes
    assert imported.ingredients == [CHUCK, SEASONING]
    assert fake_mealie.food_names == []
    element = slot(page(logged_in_client.get(f"/plans/{created}")), "2026-12-01")
    assert kind(element) == "recipe"
    assert recipe_id(element) == imported.id


@pytest.mark.skip(reason="pending: F53 parsed ingredients")
def test_f53_an_auto_imported_recipe_is_parsed(logged_in_client, fake_mealie, fake_finder):
    """PRD C4: every import the app makes, including an auto-import from an allowed site, is
    parsed."""
    _script(fake_mealie)
    add_page(fake_mealie, STEW, "Beef Stew", [CHUCK])
    fake_mealie.add_food("Chuck beef")
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})
    fake_finder.urls = [STEW]
    link_provider(logged_in_client)

    doc = page(post_plan(logged_in_client, days=1))

    (imported,) = fake_mealie.recipes
    (line,) = fake_mealie.ingredient_lines(imported)
    assert (line.quantity, line.unit, line.food) == (1.2, "kilogram", "Chuck beef")
    assert fake_mealie.food_names == ["Chuck beef"]
    assert "weren't parsed" not in doc.html


@pytest.mark.skip(reason="pending: F53 parsed ingredients")
def test_f53_a_failed_parse_of_an_auto_import_is_reported(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C4: parsing never blocks the import; the message adds "; its ingredients weren't
    parsed" (intake: for an auto-import, in the run's notes)."""
    add_page(fake_mealie, STEW, "Beef Stew", [CHUCK])
    fake_mealie.fail_parser()
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})
    fake_finder.urls = [STEW]
    link_provider(logged_in_client)

    doc = page(post_plan(logged_in_client, days=1))

    assert PLACED + NOT_PARSED in doc.text("discovery-status")
    (imported,) = fake_mealie.recipes
    assert recipe_id(slot(doc, "2026-12-01")) == imported.id
