"""Change PRD 006, C5: nested brackets and ``/`` alternative measures give clean names.

Replaces AT-034 (``test_f33_scrape_lines.py``): the same preview setup, but the card's ingredients
must include exactly ``chuck beef``. A card ingredient is one ``<span>`` inside
``suggestion-ingredients``.
"""

import json
from typing import Any

import httpx
import pytest

from tests.acceptance.helpers import Page, link_provider, page, post_plan, suggestions

URL = "https://www.recipetineats.com/beef-stew/"
LINES = [
    '1.2 kg / 2.4lb    chuck beef (, cut into 3.5 cm / 1.5" cubes (Note 1))',
    "1/2 tsp black pepper",
    "3 tbsp olive oil (, divided)",
]


def _preview(app: Any, fake_mealie: Any, lines: list[str]) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/recipes/test-scrape-url":
            url = json.loads(request.content)["url"]
            body = {"name": "Beef Stew", "orgURL": url, "recipeIngredient": lines}
            return httpx.Response(200, json=body)
        response: httpx.Response = fake_mealie.handle(request)
        return response

    app.state.mealie_transport = httpx.MockTransport(handle)


def _card_ingredients(doc: Page) -> list[str]:
    start = doc.elements.index(doc.one("suggestion-ingredients"))
    found: list[str] = []
    for element in doc.elements[start + 1 :]:
        if element.tag != "span" or element.testid:
            break
        found.append(element.text)
    return found


def _plan(app: Any, client: Any, fake_mealie: Any, fake_finder: Any, lines: list[str]) -> Any:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    _preview(app, fake_mealie, lines)
    fake_finder.urls = [URL]
    link_provider(client)
    return post_plan(client, days=1)


@pytest.mark.skip(reason="pending: F44 clean ingredient names")
def test_f44_plain_string_lines_give_clean_names(app, logged_in_client, fake_mealie, fake_finder):
    """PRD C5: `1.2 kg / 2.4lb chuck beef (, cut into ... (Note 1))` → `chuck beef`;
    `3 tbsp olive oil (, divided)` → `olive oil`; `1/2 tsp black pepper` → `black pepper`."""
    response = _plan(app, logged_in_client, fake_mealie, fake_finder, LINES)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert doc.text("suggestion-title") == "Beef Stew"
    assert sorted(_card_ingredients(doc)) == ["black pepper", "chuck beef", "olive oil"]


@pytest.mark.skip(reason="pending: F44 clean ingredient names")
@pytest.mark.parametrize(
    ("line", "name"),
    [("500 g / 1 lb chicken thighs", "chicken thighs")],
)
def test_f44_a_second_measure_after_a_slash_is_removed(
    app, logged_in_client, fake_mealie, fake_finder, line, name
):
    """PRD C5: `500 g / 1 lb chicken thighs` → `chicken thighs`."""
    response = _plan(app, logged_in_client, fake_mealie, fake_finder, [line])

    assert _card_ingredients(page(response)) == [name]


@pytest.mark.skip(reason="pending: F44 clean ingredient names")
def test_f44_a_page_with_only_blank_lines_is_still_dropped(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C1 of run fixes (carried over): a page with no usable ingredient line is dropped."""
    response = _plan(app, logged_in_client, fake_mealie, fake_finder, ["", "   "])

    assert response.status_code == 200
    assert suggestions(page(response)) == []
