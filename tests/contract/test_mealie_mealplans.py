import uuid
from datetime import date

import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient

pytestmark = pytest.mark.contract


def test_mealplans_read_back_recipe_and_note_entries_with_inclusive_bounds(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    name = f"{uuid.uuid4().hex[:8]} stew"
    created = mealie_http.post("/api/recipes", json={"name": name})
    created.raise_for_status()
    recipe = mealie_http.get(f"/api/recipes/{created.json()}")
    recipe.raise_for_status()
    recipe_id = str(recipe.json()["id"])
    first, last, outside = date(2031, 3, 3), date(2031, 3, 5), date(2031, 3, 7)
    note = f"Leftovers: {name}"
    entries = [
        {"date": first.isoformat(), "entryType": "dinner", "recipeId": recipe_id},
        {"date": last.isoformat(), "entryType": "lunch", "title": note, "text": ""},
        {"date": outside.isoformat(), "entryType": "dinner", "recipeId": recipe_id},
    ]
    for entry in entries:
        mealie_http.post("/api/households/mealplans", json=entry).raise_for_status()

    with MealieClient(mealie_url, mealie_token) as client:
        found = client.mealplans(first, last)

    assert [(item.date, item.recipe_id) for item in found] == [(first, recipe_id), (last, None)]
    assert found[1].title == note
    assert found[1].entry_type == "lunch"
