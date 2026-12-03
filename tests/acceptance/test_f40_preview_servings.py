"""Change PRD 006, C1: suggestion servings come from ``recipeYield`` in a real Mealie preview.

The test serves the preview itself, in the schema.org shape Mealie v2.8.0 uses, so it does not
depend on what ``FakeMealie`` returns by default.
"""

import json
from pathlib import Path
from typing import Any

import httpx
import pytest

from tests.acceptance.helpers import link_provider, page, post_plan, suggestions

URL = "https://www.recipetineats.com/beef-stew/"
RECORDED = Path(__file__).parents[1] / "fakes" / "recorded" / "mealie_v2_8_0_test_scrape.json"


def _preview(app: Any, fake_mealie: Any, body: dict[str, Any]) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/recipes/test-scrape-url":
            return httpx.Response(200, json=body)
        response: httpx.Response = fake_mealie.handle(request)
        return response

    app.state.mealie_transport = httpx.MockTransport(handle)


def _suggest(client: Any, fake_mealie: Any, fake_finder: Any) -> Any:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_finder.urls = [URL]
    link_provider(client)
    doc = page(post_plan(client, days=1))
    assert len(suggestions(doc)) == 1
    return doc


@pytest.mark.skip(reason="pending: F40 preview servings")
def test_f40_the_recorded_mealie_reply_shows_serves_6(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C1: the recorded Mealie v2.8.0 reply has ``"recipeYield": "6 servings"`` and no
    ``recipeServings`` → the card shows "Serves 6"."""
    _preview(app, fake_mealie, json.loads(RECORDED.read_text("utf-8")))

    doc = _suggest(logged_in_client, fake_mealie, fake_finder)

    assert doc.text("suggestion-servings") == "Serves 6"


@pytest.mark.skip(reason="pending: F40 preview servings")
@pytest.mark.parametrize(
    ("recipe_yield", "expected"),
    [
        (["4", "4 servings"], "Serves 4"),
        ("Serves 4-6", "Serves 4"),
        ("12 cookies", "Serves 12"),
        ("a big pot", None),
    ],
)
def test_f40_servings_are_the_first_whole_number_in_recipe_yield(
    app, logged_in_client, fake_mealie, fake_finder, recipe_yield, expected
):
    """PRD C1: ``["4", "4 servings"]`` → "Serves 4"; ``"Serves 4-6"`` → "Serves 4";
    ``"12 cookies"`` → "Serves 12"; ``"a big pot"`` → no servings line."""
    body = {
        "name": "Beef Stew",
        "recipeYield": recipe_yield,
        "recipeIngredient": ["chuck beef", "carrot"],
    }
    _preview(app, fake_mealie, body)

    doc = _suggest(logged_in_client, fake_mealie, fake_finder)

    if expected is None:
        assert not doc.has("suggestion-servings")
    else:
        assert doc.text("suggestion-servings") == expected
