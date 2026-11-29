import uuid

import httpx
import pytest

from mealie_manager.clients.mealie import RECIPE_PAGE_SIZE, MealieApiError, MealieClient

pytestmark = pytest.mark.contract


def _create(http: httpx.Client, name: str, ingredients: list[str], servings: int) -> str:
    """Create a recipe in Mealie and return its slug."""
    created = http.post("/api/recipes", json={"name": name})
    created.raise_for_status()
    slug = str(created.json())
    changes = {
        "recipeIngredient": [{"note": text} for text in ingredients],
        "recipeServings": servings,
    }
    http.patch(f"/api/recipes/{slug}", json=changes).raise_for_status()
    return slug


def test_list_recipes_pages_through_the_library(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    prefix = uuid.uuid4().hex[:8]
    for index in range(2):
        _create(mealie_http, f"{prefix} dish {index}", ["1 cup rice"], 2)
    with MealieClient(mealie_url, mealie_token) as client:
        first = client.list_recipes(1)
        seen = list(first.items)
        for number in range(2, first.total_pages + 1):
            seen.extend(client.list_recipes(number).items)
    assert len(first.items) <= RECIPE_PAGE_SIZE
    assert {item.name for item in seen} >= {f"{prefix} dish 0", f"{prefix} dish 1"}
    assert all(item.id and item.slug for item in seen)


def test_get_recipe_maps_ingredients_and_servings(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    name = f"{uuid.uuid4().hex[:8]} soup"
    slug = _create(mealie_http, name, ["2 cups flour", "salt"], 3)
    with MealieClient(mealie_url, mealie_token) as client:
        detail = client.get_recipe(slug)
    assert (detail.name, detail.servings) == (name, 3)
    assert [line.text for line in detail.ingredients] == ["2 cups flour", "salt"]
    assert detail.date_updated is not None


def test_get_recipe_unknown_slug_is_404(mealie_url: str, mealie_token: str) -> None:
    with MealieClient(mealie_url, mealie_token) as client, pytest.raises(MealieApiError) as info:
        client.get_recipe(f"no-such-recipe-{uuid.uuid4().hex}")
    assert info.value.status == 404
