"""The parser, food, unit and parsed-ingredient calls against real Mealie (F53, ADR-021)."""

import uuid
from typing import Any

import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.domain.models import IngredientUpdate, ParsedIngredient

pytestmark = pytest.mark.contract


def _ids(http: httpx.Client, path: str) -> set[str]:
    response = http.get(path, params={"perPage": -1})
    response.raise_for_status()
    return {str(item["id"]) for item in response.json()["items"]}


def _read(http: httpx.Client, slug: str) -> dict[str, Any]:
    response = http.get(f"/api/recipes/{slug}")
    response.raise_for_status()
    body: dict[str, Any] = response.json()
    return body


def test_parse_ingredients_returns_one_result_per_line_and_creates_nothing(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    before = (_ids(mealie_http, "/api/foods"), _ids(mealie_http, "/api/units"))
    with MealieClient(mealie_url, mealie_token) as client:
        first, second = client.parse_ingredients(["2 cups flour", "salt and pepper to taste"])
    assert first.food is not None
    assert second.note or second.food
    assert (_ids(mealie_http, "/api/foods"), _ids(mealie_http, "/api/units")) == before


def test_foods_and_units_round_trip(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    suffix = uuid.uuid4().hex[:8]
    with MealieClient(mealie_url, mealie_token) as client:
        food = client.create_food(f"food {suffix}")
        unit = client.create_unit(f"unit {suffix}")
        assert food in client.list_foods()
        assert unit in client.list_units()
    assert (food.name, unit.name) == (f"food {suffix}", f"unit {suffix}")


def test_save_parsed_ingredients_rewrites_only_the_named_lines(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    suffix = uuid.uuid4().hex[:8]
    created = mealie_http.post("/api/recipes", json={"name": f"{suffix} bread"})
    created.raise_for_status()
    slug = str(created.json())
    body = _read(mealie_http, slug)
    texts = ["2 cups flour", "salt to taste"]
    body["recipeIngredient"] = [{"note": texts[0], "title": "Dough"}, {"note": texts[1]}]
    body["recipeServings"] = 3
    mealie_http.put(f"/api/recipes/{slug}", json=body).raise_for_status()
    before = _read(mealie_http, slug)
    with MealieClient(mealie_url, mealie_token) as client:
        food = client.create_food(f"flour {suffix}")
        unit = client.create_unit(f"cup {suffix}")
        client.save_parsed_ingredients(
            slug,
            [
                IngredientUpdate(0, texts[0], ParsedIngredient(2.0, unit, food, "sifted")),
                IngredientUpdate(1, texts[1], ParsedIngredient(0.0, None, None, "")),
            ],
        )
        detail = client.get_recipe(slug)
        first_page = client.list_recipes(1)
        listed = list(first_page.items)
        for page in range(2, first_page.total_pages + 1):
            listed.extend(client.list_recipes(page).items)
    after = _read(mealie_http, slug)
    first, second = after["recipeIngredient"]
    assert (first["quantity"], first["note"]) == (2.0, "sifted")
    assert (first["unit"]["id"], first["food"]["id"]) == (unit.id, food.id)
    assert (second["quantity"], second["unit"], second["food"]) == (0, None, None)
    assert second["note"] == texts[1]
    old_first = before["recipeIngredient"][0]
    assert first["referenceId"] == old_first["referenceId"]
    assert first["title"] == "Dough"
    assert first["originalText"] == (old_first.get("originalText") or texts[0])
    assert after["settings"] == {**before["settings"], "disableAmount": False}
    assert (after["name"], after["recipeServings"]) == (before["name"], before["recipeServings"])
    assert detail.date_updated == next(r.date_updated for r in listed if r.slug == slug)
