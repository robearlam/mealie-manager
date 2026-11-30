from datetime import date

import httpx

from tests.fakes.fake_mealie import FakeMealie

MEALPLANS = "/api/households/mealplans"
LISTS = "/api/households/shopping/lists"


def _client(fake: FakeMealie) -> httpx.Client:
    return httpx.Client(
        transport=fake.transport,
        base_url=fake.base_url,
        headers={"Authorization": f"Bearer {fake.api_key}"},
    )


def test_mealplan_create_stores_a_recipe_entry() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["leek"])
    response = _client(fake).post(
        MEALPLANS, json={"date": "2026-12-01", "entryType": "dinner", "recipeId": recipe.id}
    )
    assert response.status_code == 201
    assert [(e.date, e.entry_type, e.recipe_id) for e in fake.mealplans] == [
        (date(2026, 12, 1), "dinner", recipe.id)
    ]
    assert len(fake.writes) == 1


def test_mealplan_create_stores_a_note_entry() -> None:
    fake = FakeMealie()
    response = _client(fake).post(
        MEALPLANS,
        json={"date": "2026-12-01", "entryType": "lunch", "title": "Leftovers: Soup", "text": ""},
    )
    assert response.status_code == 201
    assert (fake.mealplans[0].title, fake.mealplans[0].recipe_id) == ("Leftovers: Soup", None)


def test_mealplan_create_fails_with_500_where_told_to_and_stores_nothing() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["leek"])
    fake.fail_mealplan_on(date(2026, 12, 1), "dinner")
    response = _client(fake).post(
        MEALPLANS, json={"date": "2026-12-01", "entryType": "dinner", "recipeId": recipe.id}
    )
    assert response.status_code == 500
    assert fake.mealplans == []
    assert len(fake.writes) == 1


def test_mealplan_create_with_an_unknown_recipe_is_404() -> None:
    fake = FakeMealie()
    response = _client(fake).post(
        MEALPLANS, json={"date": "2026-12-01", "entryType": "dinner", "recipeId": "nope"}
    )
    assert response.status_code == 404
    assert fake.mealplans == []


def test_mealplan_create_without_recipe_or_title_is_422() -> None:
    fake = FakeMealie()
    response = _client(fake).post(MEALPLANS, json={"date": "2026-12-01", "entryType": "dinner"})
    assert response.status_code == 422


def test_shopping_list_create_and_add_recipe() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["leek"])
    http = _client(fake)
    created = http.post(LISTS, json={"name": "Plan"})
    assert created.status_code == 201
    list_id = created.json()["id"]
    added = http.post(f"{LISTS}/{list_id}/recipe/{recipe.id}", json={"recipeIncrementQuantity": 1})
    assert added.status_code == 200
    assert fake.shopping_lists[0].name == "Plan"
    assert fake.shopping_lists[0].recipe_ids == [recipe.id]


def test_add_recipe_to_unknown_list_or_recipe_is_404() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["leek"])
    http = _client(fake)
    assert http.post(f"{LISTS}/nope/recipe/{recipe.id}", json={}).status_code == 404
    list_id = http.post(LISTS, json={"name": "Plan"}).json()["id"]
    assert http.post(f"{LISTS}/{list_id}/recipe/nope", json={}).status_code == 404
    assert fake.shopping_lists[0].recipe_ids == []
