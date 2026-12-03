"""Change PRD 006, C10: suggestion cards highlight shared ingredients by canonical name.

Contract: each ingredient on a card is one ``<span>`` inside ``suggestion-ingredients``; a
highlighted (shared) one also carries ``data-shared="true"``, and the others do not.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import Page, add_page, link_provider, page, post_plan

URL = "https://www.bbcgoodfood.com/recipes/chicken-lentils"


def _card(doc: Page) -> dict[str, bool]:
    """Ingredient text -> whether it is highlighted."""
    start = doc.elements.index(doc.one("suggestion-ingredients"))
    found: dict[str, bool] = {}
    for element in doc.elements[start + 1 :]:
        if element.tag != "span" or element.testid:
            break
        found[element.text] = element.attrs.get("data-shared") == "true"
    return found


def _suggest(client: Any, fake_mealie: Any, fake_finder: Any, lines: list[str]) -> Page:
    fake_mealie.add_recipe("Chicken and rice", ["chicken breast", "rice"])
    add_page(fake_mealie, URL, "Chicken lentils", lines)
    fake_finder.urls = [URL]
    return page(post_plan(client, days=1))


@pytest.mark.skip(reason="pending: F49 card highlighting")
def test_f49_an_ingredient_with_the_same_canonical_name_is_highlighted(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C10: the plan cooks `chicken breast`; the suggestion lists `chicken breasts, diced`,
    labelled `chicken breast` → that ingredient is highlighted and the others are not."""
    fake_classifier.label("chicken breast", "chicken breast", perishable=True)
    link_provider(logged_in_client)

    doc = _suggest(
        logged_in_client, fake_mealie, fake_finder, ["chicken breasts, diced", "lentils"]
    )

    card = _card(doc)
    assert len(card) == 2
    assert [shared for name, shared in card.items() if "chicken" in name] == [True]
    assert card["lentils"] is False


@pytest.mark.skip(reason="pending: F49 card highlighting")
def test_f49_without_ai_highlighting_is_by_name(logged_in_client, fake_mealie, fake_finder):
    """PRD C10: no AI provider → highlighting works as today, by name. Suggestions are only
    found with a provider, so the provider is removed after the plan is made."""
    link_provider(logged_in_client)
    fake_mealie.add_recipe("Chicken and rice", ["chicken breast", "rice"])
    add_page(fake_mealie, URL, "Chicken lentils", ["rice", "lentils"])
    fake_finder.urls = [URL]
    created = post_plan(logged_in_client, days=1)
    logged_in_client.post("/settings/providers/anthropic/delete")

    card = _card(page(logged_in_client.get(created.url.path)))

    assert card == {"rice": True, "lentils": False}
