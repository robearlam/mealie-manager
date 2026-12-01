"""Change PRD 003, C5b: web suggestion swaps follow reuse; plan figures use canonical names."""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan, slots, suggestions

URL = "https://www.bbcgoodfood.com/recipes/pepper-fried-rice"
MINUS = chr(0x2212)
TIMES = chr(0x00D7)


def _plan_a_and_c(fake_mealie: Any) -> tuple[Any, Any]:
    a = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])
    c = fake_mealie.add_recipe("Beef lasagne", ["beef mince", "pasta sheets", "tomato", "cheese"])
    return a, c


def _slot_key(doc: Any, recipe_id: str) -> str:
    for (day, meal), element in slots(doc).items():
        if element.get("data-recipe-id") == recipe_id:
            return f"{day.isoformat()}-{meal}"
    raise AssertionError(f"recipe {recipe_id} is not in the plan")


@pytest.mark.skip(reason="pending: F24 reuse suggestions")
def test_f24_suggestion_swaps_for_the_slot_where_reuse_rises(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C5b (no AI): a plan of A (chicken, peppers, rice, soy sauce) and C (beef mince, pasta
    sheets, tomato, cheese); suggestion S (rice, peppers, egg, soy sauce) → offered as a swap
    for C (reuse rises from 0 to 3), and its card shows minus 3 ingredients to buy (8 distinct
    become 5)."""
    _, c = _plan_a_and_c(fake_mealie)
    add_page(fake_mealie, URL, "Pepper fried rice", ["rice", "peppers", "egg", "soy sauce"])
    fake_finder.urls = [URL]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, people=2)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    card = suggestions(doc)[0]
    assert card.get("data-placement-kind") == "swap"
    assert card.get("data-placement") == _slot_key(doc, c.id)
    assert doc.text("suggestion-saving") == f"{MINUS}3 ingredients to buy"


@pytest.mark.skip(reason="pending: F24 reuse suggestions")
def test_f24_no_reuse_gain_is_an_extra_option(logged_in_client, fake_mealie, fake_finder):
    """PRD C5b: a suggestion that neither fills an empty slot nor strictly raises the plan's
    reuse score stays an extra option (placement none) with `no change to the shopping list`."""
    _plan_a_and_c(fake_mealie)
    add_page(fake_mealie, URL, "Lentil soup", ["lentils", "carrot", "stock"])
    fake_finder.urls = [URL]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, people=2)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert suggestions(doc)[0].get("data-placement-kind") == "none"
    assert doc.text("suggestion-saving") == "no change to the shopping list"


@pytest.mark.skip(reason="pending: F24 reuse suggestions")
def test_f24_chips_use_canonical_names_with_a_provider(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C5b: with AI linked, slot E's `2 chicken breasts, diced` and slot F's `chicken breast`
    show the chip `chicken breast` with a count of 2 (multiplication sign, then 2)."""
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])
    fake_classifier.label("chicken breast", "chicken breast", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, people=2)

    doc = page(response)
    assert doc.has("shared-chicken breast")
    assert f"{TIMES}2" in doc.text("shared-chicken breast")


@pytest.mark.skip(reason="pending: F24 reuse suggestions")
def test_f24_summary_counts_use_canonical_names_with_a_provider(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C5b: the summary bar compares ingredients by canonical name when AI is linked, so
    E (chicken breast, rice) and F (chicken breast, broccoli) need 3 distinct items to buy and
    share 1."""
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])
    fake_classifier.label("chicken breast", "chicken breast", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, people=2)

    doc = page(response)
    assert doc.text("summary-to-buy") == "3"
    assert doc.text("summary-shared") == "1"


@pytest.mark.skip(reason="pending: F24 reuse suggestions")
def test_f24_without_ai_chips_keep_their_current_meaning(logged_in_client, fake_mealie):
    """PRD C5b: with no AI provider the chips and summary compare by key, as AT-016 says; a
    different spelling of the same food is not shared."""
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])

    response = post_plan(logged_in_client, days=2, people=2)

    assert not page(response).has("shared-chicken breast")
