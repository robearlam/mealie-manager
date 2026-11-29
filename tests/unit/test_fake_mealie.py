from datetime import date

import httpx
import pytest

from tests.fakes.fake_mealie import FakeMealie, UnexpectedRequestError


def _client(fake: FakeMealie, key: str | None = None) -> httpx.Client:
    return httpx.Client(
        transport=fake.transport,
        base_url=fake.base_url,
        headers={"Authorization": f"Bearer {key or fake.api_key}"},
    )


def test_add_recipe_returns_recipe_with_id_and_name() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Chili Con Carne", ["beans"], org_url="https://x.test/chili")
    assert recipe.name == "Chili Con Carne"
    assert recipe.slug == "chili-con-carne"
    assert recipe.servings is None
    assert recipe.org_url == "https://x.test/chili"
    assert fake.recipes == [recipe]
    assert fake.add_recipe("Other", []).id != recipe.id


def test_add_mealplan_records_entry() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["leek"])
    entry = fake.add_mealplan(date(2026, 12, 1), recipe=recipe)
    note = fake.add_mealplan(date(2026, 12, 2), title="Takeaway", entry_type="lunch")
    assert (entry.date, entry.entry_type, entry.recipe_id) == (
        date(2026, 12, 1),
        "dinner",
        recipe.id,
    )
    assert (note.title, note.entry_type, note.recipe_id) == ("Takeaway", "lunch", None)
    assert fake.mealplans == [entry, note]


def test_fail_mealplan_on_is_remembered() -> None:
    fake = FakeMealie()
    fake.fail_mealplan_on(date(2026, 12, 1), "dinner")
    assert fake.should_fail_mealplan(date(2026, 12, 1), "dinner")
    assert not fake.should_fail_mealplan(date(2026, 12, 1), "lunch")


def test_requests_recorded_and_get_is_not_a_write() -> None:
    fake = FakeMealie()
    response = _client(fake).get("/api/app/about")
    assert response.status_code == 200
    assert response.json() == {"version": "v2.8.0"}
    assert len(fake.requests) == 1
    assert fake.writes == []


def test_non_get_is_a_write_but_test_scrape_is_not() -> None:
    fake = FakeMealie()
    client = _client(fake)
    for path in ("/api/recipes/create/url", "/api/recipes/test-scrape-url"):
        with pytest.raises(UnexpectedRequestError):
            client.post(path, json={})
    assert len(fake.requests) == 2
    assert [r.url.path for r in fake.writes] == ["/api/recipes/create/url"]


def test_foreign_host_raises_connect_error() -> None:
    fake = FakeMealie()
    client = httpx.Client(transport=fake.transport)
    with pytest.raises(httpx.ConnectError):
        client.get("https://elsewhere.example.org/api/app/about")
    assert fake.requests == []


def test_wrong_api_key_gives_401() -> None:
    fake = FakeMealie()
    assert _client(fake, "wrong").get("/api/app/about").status_code == 401
    assert len(fake.requests) == 1


def test_recipe_listing_returns_pagination_envelope() -> None:
    fake = FakeMealie()
    for index in range(3):
        fake.add_recipe(f"Dish {index}", ["x"])
    body = _client(fake).get("/api/recipes", params={"page": 2, "perPage": 2}).json()
    assert (body["page"], body["per_page"], body["total"], body["total_pages"]) == (2, 2, 3, 2)
    assert [item["name"] for item in body["items"]] == ["Dish 2"]


def test_unknown_endpoint_raises_unexpected_request() -> None:
    fake = FakeMealie()
    with pytest.raises(UnexpectedRequestError):
        _client(fake).get("/api/households/mealplans")
    assert issubclass(UnexpectedRequestError, AssertionError)
