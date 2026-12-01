import json

import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient
from tests.fakes.fake_mealie import FakeMealie


def _detail_client(extra: dict[str, object]) -> MealieClient:
    body = {"id": "1", "slug": "a", "name": "A", **extra}
    transport = httpx.MockTransport(lambda request: httpx.Response(200, content=json.dumps(body)))
    return MealieClient("https://m.example.com", "k", transport)


def test_tags_and_categories_are_merged_lower_cased_and_deduplicated() -> None:
    fake = FakeMealie()
    fake.add_recipe(
        "Soup", ["salt"], tags=["Breakfast", " Vegan "], categories=["breakfast", "Lunch"]
    )
    with MealieClient(fake.base_url, fake.api_key, fake.transport) as client:
        detail = client.get_recipe("soup")
        (summary,) = client.list_recipes(1).items
    expected = frozenset({"breakfast", "vegan", "lunch"})
    assert detail.tags == expected
    assert summary.tags == expected


def test_recipe_without_tags_has_an_empty_set() -> None:
    fake = FakeMealie()
    fake.add_recipe("Soup", ["salt"])
    with MealieClient(fake.base_url, fake.api_key, fake.transport) as client:
        assert client.get_recipe("soup").tags == frozenset()


@pytest.mark.parametrize(
    "extra",
    [
        {},
        {"tags": None, "recipeCategory": None},
        {"tags": "Breakfast", "recipeCategory": 3},
        {"tags": {"name": "Breakfast"}},
        {"tags": [None, 4, "Lunch", {"slug": "x"}, {"name": 5}, {"name": "  "}]},
    ],
)
def test_missing_or_malformed_tags_give_an_empty_set(extra: dict[str, object]) -> None:
    assert _detail_client(extra).get_recipe("a").tags == frozenset()


def test_malformed_entries_are_skipped_but_valid_ones_kept() -> None:
    client = _detail_client(
        {"tags": [None, {"name": "Dinner"}], "recipeCategory": ["x", {"name": "Lunch"}]}
    )
    assert client.get_recipe("a").tags == frozenset({"dinner", "lunch"})


def test_fake_update_recipe_changes_tags_and_bumps_date_updated() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["salt"])
    before = recipe.date_updated
    fake.update_recipe(recipe, tags=["Breakfast"], categories=["Lunch"])
    with MealieClient(fake.base_url, fake.api_key, fake.transport) as client:
        detail = client.get_recipe("soup")
    assert detail.tags == frozenset({"breakfast", "lunch"})
    assert detail.date_updated != before
