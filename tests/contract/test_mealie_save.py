import uuid
from datetime import date

import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient

pytestmark = pytest.mark.contract

DAY = date(2031, 4, 7)


def _recipe(http: httpx.Client, label: str) -> str:
    created = http.post("/api/recipes", json={"name": f"{uuid.uuid4().hex[:8]} {label}"})
    created.raise_for_status()
    detail = http.get(f"/api/recipes/{created.json()}")
    detail.raise_for_status()
    return str(detail.json()["id"])


def test_create_mealplan_entry_writes_a_recipe_entry_and_a_note(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    recipe_id = _recipe(mealie_http, "stew")
    with MealieClient(mealie_url, mealie_token) as client:
        client.create_mealplan_entry(DAY, "dinner", recipe_id=recipe_id)
        client.create_mealplan_entry(DAY, "lunch", title="Leftovers: stew")
        found = client.mealplans(DAY, DAY)
    by_type = {entry.entry_type: entry for entry in found}
    assert by_type["dinner"].recipe_id == recipe_id
    assert by_type["lunch"].recipe_id is None
    assert by_type["lunch"].title == "Leftovers: stew"


def test_delete_mealplan_entry_removes_it_and_a_second_delete_is_a_404(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    recipe_id = _recipe(mealie_http, "pie")
    with MealieClient(mealie_url, mealie_token) as client:
        entry_id = client.create_mealplan_entry(DAY, "dinner", recipe_id=recipe_id)
        assert entry_id is not None
        assert [e.recipe_id for e in client.mealplans(DAY, DAY)] == [recipe_id]
        client.delete_mealplan_entry(entry_id)
        assert client.mealplans(DAY, DAY) == ()
        client.delete_mealplan_entry(entry_id)
    again = mealie_http.delete(f"/api/households/mealplans/{entry_id}")
    assert again.status_code == 404


def test_create_shopping_list_returns_an_id_and_the_name(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    name = f"Mealie Manager {uuid.uuid4().hex[:8]}"
    with MealieClient(mealie_url, mealie_token) as client:
        created = client.create_shopping_list(name)
    assert created.name == name
    stored = mealie_http.get(f"/api/households/shopping/lists/{created.id}")
    stored.raise_for_status()
    assert stored.json()["name"] == name


def test_add_recipe_to_list_puts_the_ingredients_of_both_recipes_on_the_list(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    first = _recipe(mealie_http, "one")
    second = _recipe(mealie_http, "two")
    for recipe_id, food in ((first, "contract carrots"), (second, "contract leeks")):
        detail = mealie_http.get(f"/api/recipes/{recipe_id}")
        body = detail.json()
        body["recipeIngredient"] = [{"note": food, "title": "", "quantity": 1}]
        mealie_http.put(f"/api/recipes/{body['slug']}", json=body).raise_for_status()
    with MealieClient(mealie_url, mealie_token) as client:
        created = client.create_shopping_list(f"Mealie Manager {uuid.uuid4().hex[:8]}")
        client.add_recipe_to_list(created.id, first)
        client.add_recipe_to_list(created.id, second)
    stored = mealie_http.get(f"/api/households/shopping/lists/{created.id}")
    stored.raise_for_status()
    notes = " ".join(str(item.get("note", "")) for item in stored.json()["listItems"])
    assert "contract carrots" in notes
    assert "contract leeks" in notes
