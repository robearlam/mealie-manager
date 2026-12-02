"""Change PRD 005, C1: Mealie's preview returns ingredient lines as plain strings.

The test serves the preview itself, in the shape Mealie v2.8.0 uses, so it does not depend on
what ``FakeMealie`` returns by default.
"""

import json
from typing import Any

import httpx
import pytest

from tests.acceptance.helpers import link_provider, page, post_plan, suggestions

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


@pytest.mark.skip(reason="pending: F33 plain-string ingredient lines")
def test_f33_plain_string_lines_become_a_suggestion(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C1: Mealie previews the beef stew page with the name "Beef Stew" and
    ``recipeIngredient`` as plain strings → it becomes a suggestion titled "Beef Stew", with its
    ingredients read from those lines."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    _preview(app, fake_mealie, LINES)
    fake_finder.urls = [URL]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert doc.text("suggestion-title") == "Beef Stew"
    assert "chuck beef" in doc.text("suggestion-ingredients")


@pytest.mark.skip(reason="pending: F33 plain-string ingredient lines")
def test_f33_a_page_with_only_blank_lines_is_still_dropped(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C1: a page is still dropped when it has no usable ingredient line."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    _preview(app, fake_mealie, ["", "   "])
    fake_finder.urls = [URL]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    assert response.status_code == 200
    assert suggestions(page(response)) == []
