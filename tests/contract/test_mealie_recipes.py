import uuid

import httpx
import pytest

from mealie_manager.clients.mealie import RECIPE_PAGE_SIZE, MealieApiError, MealieClient
from mealie_manager.domain.models import Nutrition

pytestmark = pytest.mark.contract


def _create(http: httpx.Client, name: str, ingredients: list[str], servings: int) -> str:
    """Create a recipe in Mealie and return its slug."""
    created = http.post("/api/recipes", json={"name": name})
    created.raise_for_status()
    slug = str(created.json())
    # Mealie v2.8 answers a partial PATCH with a 500 (ValidationError); update the full recipe.
    recipe = http.get(f"/api/recipes/{slug}")
    recipe.raise_for_status()
    body = recipe.json()
    body["recipeIngredient"] = [{"note": text} for text in ingredients]
    body["recipeServings"] = servings
    http.put(f"/api/recipes/{slug}", json=body).raise_for_status()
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


def test_get_recipe_reads_nutrition_figures(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    prefix = uuid.uuid4().hex[:8]
    plain = _create(mealie_http, f"{prefix} plain", ["salt"], 2)
    slug = _create(mealie_http, f"{prefix} measured", ["salt"], 2)
    recipe = mealie_http.get(f"/api/recipes/{slug}")
    recipe.raise_for_status()
    body = recipe.json()
    body["nutrition"] = {"calories": "412", "proteinContent": "31.5"}
    mealie_http.put(f"/api/recipes/{slug}", json=body).raise_for_status()
    with MealieClient(mealie_url, mealie_token) as client:
        assert client.get_recipe(slug).nutrition == Nutrition("412", "31.5")
        assert client.get_recipe(plain).nutrition == Nutrition()


def test_tags_and_categories_read_back_merged_and_lower_cased(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    name = f"{uuid.uuid4().hex[:8]} tagged"
    slug = _create(mealie_http, name, ["salt"], 2)
    recipe = mealie_http.get(f"/api/recipes/{slug}")
    recipe.raise_for_status()
    body = recipe.json()
    tag = f"Breakfast{uuid.uuid4().hex[:6]}"
    category = f"Not A Meal{uuid.uuid4().hex[:6]}"
    for field, label in (("tags", tag), ("recipeCategory", category)):
        kind = "tags" if field == "tags" else "categories"
        made = mealie_http.post(f"/api/organizers/{kind}", json={"name": label})
        made.raise_for_status()
        body[field] = [made.json()]
    mealie_http.put(f"/api/recipes/{slug}", json=body).raise_for_status()
    expected = frozenset({tag.lower(), category.lower()})
    with MealieClient(mealie_url, mealie_token) as client:
        assert client.get_recipe(slug).tags == expected
        seen = [item for n in range(1, 4) for item in client.list_recipes(n).items]
    listed = next((item for item in seen if item.slug == slug), None)
    assert listed is None or listed.tags == expected


def test_get_recipe_unknown_slug_is_404(mealie_url: str, mealie_token: str) -> None:
    with MealieClient(mealie_url, mealie_token) as client, pytest.raises(MealieApiError) as info:
        client.get_recipe(f"no-such-recipe-{uuid.uuid4().hex}")
    assert info.value.status == 404
