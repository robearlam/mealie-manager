"""Change PRD 002, feature 5: ingredients saved on a suggestion card."""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan, suggestions

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
MINUS = chr(0x2212)


def _suggest(fake_mealie: Any, fake_finder: Any, client: Any, ingredients: list[str]) -> None:
    add_page(fake_mealie, URL, "Web recipe", ingredients)
    fake_finder.urls = [URL]
    link_provider(client)


@pytest.mark.skip(reason="pending: F17 suggestion saving")
def test_f17_filling_an_empty_slot_with_one_new_ingredient(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD change F5: a suggestion that fills an empty slot and needs one ingredient the plan
    doesn't already have shows `+1 ingredient to buy`. The library has 2 recipes and the plan 3
    dinners, so one slot is empty; the plan needs chicken, rice and peppers, the suggestion adds
    onion."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers"])
    _suggest(fake_mealie, fake_finder, logged_in_client, ["chicken", "rice", "onion"])

    response = post_plan(logged_in_client, start="2026-12-01", days=3, people=2)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert suggestions(doc)[0].get("data-placement-kind") == "fill"
    assert doc.text("suggestion-saving") == "+1 ingredient to buy"


@pytest.mark.skip(reason="pending: F17 suggestion saving")
def test_f17_replacing_a_recipe_removes_two_ingredients(logged_in_client, fake_mealie, fake_finder):
    """PRD change F5: a suggestion that replaces a slot's recipe and so removes two
    ingredients only that recipe needed shows `-2 ingredients to buy` (minus is U+2212). The plan
    (chicken, rice, beef, carrot) would need only chicken and rice if the web recipe replaced
    the beef dish."""
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    _suggest(fake_mealie, fake_finder, logged_in_client, ["chicken", "rice"])

    response = post_plan(logged_in_client, start="2026-12-01", days=2, people=2)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert suggestions(doc)[0].get("data-placement-kind") == "swap"
    assert doc.text("suggestion-saving") == f"{MINUS}2 ingredients to buy"


@pytest.mark.skip(reason="pending: F17 suggestion saving")
def test_f17_extra_option_shows_no_change(logged_in_client, fake_mealie, fake_finder):
    """PRD change F5: no change shows `no change to the shopping list`. A suggestion that
    would need more ingredients than the recipe it could replace is an extra option (placement
    none) and is not placed in a slot."""
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    _suggest(fake_mealie, fake_finder, logged_in_client, ["beef", "carrot", "onion"])

    response = post_plan(logged_in_client, start="2026-12-01", days=1, people=2)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert suggestions(doc)[0].get("data-placement-kind") == "none"
    assert doc.text("suggestion-saving") == "no change to the shopping list"


@pytest.mark.skip(reason="pending: F17 suggestion saving")
def test_f17_staples_do_not_count_towards_the_saving(logged_in_client, fake_mealie, fake_finder):
    """ADR-010: staples are excluded from the saving as from every other figure. Salt in the
    suggestion alone changes nothing: the fill needs only one new non-staple, so +1 not +2."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers"])
    _suggest(fake_mealie, fake_finder, logged_in_client, ["chicken", "onion", "salt"])

    response = post_plan(logged_in_client, start="2026-12-01", days=3, people=2)

    assert page(response).text("suggestion-saving") == "+1 ingredient to buy"
