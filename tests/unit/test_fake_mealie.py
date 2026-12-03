from datetime import date

import httpx
import pytest

from tests.fakes.fake_mealie import FakeMealie, ScrapeResult, UnexpectedRequestError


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
    assert _client(fake, "wrong").get("/api/recipes").status_code == 401
    assert len(fake.requests) == 1


def test_about_is_public_like_real_mealie() -> None:
    fake = FakeMealie()
    assert _client(fake, "wrong").get("/api/app/about").status_code == 200


@pytest.mark.parametrize(("servings", "recipe_yield"), [(4, "4 servings"), (None, None)])
def test_test_scrape_sends_recipe_yield_and_no_recipe_servings(
    servings: int | None, recipe_yield: str | None
) -> None:
    fake = FakeMealie()
    url = "https://x.test/soup"
    fake.pages[url] = ScrapeResult("Soup", ["leek"], servings, url)
    body = _client(fake).post("/api/recipes/test-scrape-url", json={"url": url}).json()
    assert "recipeServings" not in body
    assert body.get("recipeYield") == recipe_yield
    assert ("recipeYield" in body) is (servings is not None)


def test_recipe_listing_returns_pagination_envelope() -> None:
    fake = FakeMealie()
    for index in range(3):
        fake.add_recipe(f"Dish {index}", ["x"])
    body = _client(fake).get("/api/recipes", params={"page": 2, "perPage": 2}).json()
    assert (body["page"], body["per_page"], body["total"], body["total_pages"]) == (2, 2, 3, 2)
    assert [item["name"] for item in body["items"]] == ["Dish 2"]


def test_recipe_listing_items_carry_summary_fields() -> None:
    fake = FakeMealie()
    fake.add_recipe("Soup", ["leek"], servings=4, org_url="https://x.test/soup")
    fake.add_recipe("Stew", ["beef"])
    items = _client(fake).get("/api/recipes").json()["items"]
    assert items[0]["dateUpdated"] == "2026-01-01T00:00:00+00:00"
    detail = _client(fake).get("/api/recipes/soup").json()
    assert detail["dateUpdated"] == "2026-01-01T00:00:00Z"  # real Mealie spells them apart
    assert (items[0]["recipeServings"], items[0]["orgURL"]) == (4, "https://x.test/soup")
    assert (items[1]["recipeServings"], items[1]["orgURL"]) == (0, "")


def test_recipe_detail_returns_ingredients_with_foods() -> None:
    fake = FakeMealie()
    fake.add_recipe("Soup", ["2 red onions", "salt"], foods={"2 red onions": "Red Onion"})
    body = _client(fake).get("/api/recipes/soup").json()
    assert body["slug"] == "soup"
    assert body["recipeIngredient"][0]["food"] == {"name": "Red Onion"}
    assert body["recipeIngredient"][1] == {
        "food": None,
        "note": "salt",
        "display": "salt",
        "originalText": "salt",
    }


def test_unknown_recipe_detail_is_404() -> None:
    assert _client(FakeMealie()).get("/api/recipes/nope").status_code == 404


def test_update_recipe_bumps_date_updated_and_delete_removes() -> None:
    fake = FakeMealie()
    soup = fake.add_recipe("Soup", ["leek"])
    before = soup.date_updated
    fake.update_recipe(soup, ingredients=["onion"], servings=3, org_url="https://x.test/s")
    assert soup.date_updated != before
    assert (soup.ingredients, soup.servings, soup.org_url) == (["onion"], 3, "https://x.test/s")
    fake.delete_recipe(soup)
    assert fake.recipes == []


def _mealplans(fake: FakeMealie, **params: str | int) -> dict[str, object]:
    body: dict[str, object] = _client(fake).get("/api/households/mealplans", params=params).json()
    return body


def test_mealplans_filter_is_inclusive_and_ordered_by_date() -> None:
    fake = FakeMealie()
    soup = fake.add_recipe("Soup", ["leek"])
    fake.add_mealplan(date(2026, 12, 3), recipe=soup)
    fake.add_mealplan(date(2026, 12, 1), recipe=soup)
    fake.add_mealplan(date(2026, 12, 5), title="Dinner out")
    fake.add_mealplan(date(2026, 11, 30), recipe=soup)
    body = _mealplans(fake, start_date="2026-12-01", end_date="2026-12-03")
    items = body["items"]
    assert isinstance(items, list)
    assert [item["date"] for item in items] == ["2026-12-01", "2026-12-03"]
    assert body["total"] == 2


def test_mealplans_note_has_null_recipe_id_and_title() -> None:
    fake = FakeMealie()
    fake.add_mealplan(date(2026, 12, 1), title="Leftovers: Soup")
    body = _mealplans(fake, start_date="2026-12-01", end_date="2026-12-01")
    items = body["items"]
    assert isinstance(items, list)
    assert items[0]["recipeId"] is None
    assert items[0]["title"] == "Leftovers: Soup"
    assert items[0]["entryType"] == "dinner"


def test_mealplans_are_paged() -> None:
    fake = FakeMealie()
    for offset in range(5):
        fake.add_mealplan(date(2026, 12, 1 + offset), title=f"n{offset}")
    first = _mealplans(fake, start_date="2026-12-01", end_date="2026-12-31", perPage=2, page=1)
    last = _mealplans(fake, start_date="2026-12-01", end_date="2026-12-31", perPage=2, page=3)
    assert first["total_pages"] == 3
    assert isinstance(first["items"], list)
    assert len(first["items"]) == 2
    assert isinstance(last["items"], list)
    assert [item["title"] for item in last["items"]] == ["n4"]


@pytest.mark.parametrize(
    "params", [{}, {"start_date": "2026-12-01"}, {"start_date": "x", "end_date": "2026-12-01"}]
)
def test_mealplans_without_a_valid_date_range_raises(params: dict[str, str]) -> None:
    with pytest.raises(UnexpectedRequestError):
        _mealplans(FakeMealie(), **params)


def test_unknown_endpoint_raises_unexpected_request() -> None:
    fake = FakeMealie()
    with pytest.raises(UnexpectedRequestError):
        _client(fake).get("/api/households/mealplans")
    assert issubclass(UnexpectedRequestError, AssertionError)
