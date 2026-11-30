import json
from datetime import date

import httpx
import pytest

from mealie_manager.clients.mealie import (
    MealieApiError,
    MealieAuthError,
    MealieClient,
    MealieUnreachableError,
)
from mealie_manager.domain.models import ShoppingList
from tests.fakes.fake_mealie import FakeMealie

DAY = date(2026, 12, 1)


def _scripted(
    *outcomes: httpx.Response | Exception,
) -> tuple[MealieClient, list[httpx.Request]]:
    calls: list[httpx.Request] = []
    queue = list(outcomes)

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return MealieClient("https://m.example.com", "k", httpx.MockTransport(handle)), calls


def test_recipe_entry_body_has_recipe_id_and_no_title() -> None:
    client, calls = _scripted(httpx.Response(201, json={}))
    client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1")
    assert calls[0].method == "POST"
    assert calls[0].url.path == "/api/households/mealplans"
    assert json.loads(calls[0].content) == {
        "date": "2026-12-01",
        "entryType": "dinner",
        "recipeId": "r-1",
    }


def test_note_entry_body_has_title_and_text_and_no_recipe_id() -> None:
    client, calls = _scripted(httpx.Response(201, json={}))
    client.create_mealplan_entry(DAY, "lunch", title="Leftovers: Stew")
    assert json.loads(calls[0].content) == {
        "date": "2026-12-01",
        "entryType": "lunch",
        "title": "Leftovers: Stew",
        "text": "",
    }


def test_create_mealplan_entry_returns_the_entry_id() -> None:
    client, _ = _scripted(httpx.Response(201, json={"id": "e-1"}), httpx.Response(201, json={}))
    assert client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1") == "e-1"
    assert client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1") is None


def test_create_mealplan_entry_accepts_an_integer_id_and_returns_it_as_str() -> None:
    client, _ = _scripted(
        httpx.Response(201, json={"id": 1}),
        httpx.Response(201, json={"id": True}),
        httpx.Response(201, json={"id": ""}),
    )
    assert client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1") == "1"
    assert client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1") is None
    assert client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1") is None


def test_delete_mealplan_entry_path_and_quoting() -> None:
    client, calls = _scripted(httpx.Response(200, json={}))
    client.delete_mealplan_entry("e/1")
    assert calls[0].method == "DELETE"
    assert calls[0].url.raw_path == b"/api/households/mealplans/e%2F1"


def test_delete_mealplan_entry_404_means_already_gone() -> None:
    client, _ = _scripted(httpx.Response(404, json={}))
    client.delete_mealplan_entry("e-1")


def test_delete_mealplan_entry_errors_and_no_retry() -> None:
    request = httpx.Request("DELETE", "https://m.example.com")
    client, calls = _scripted(
        httpx.Response(401),
        httpx.Response(500, text="boom"),
        httpx.ConnectError("down", request=request),
        httpx.Response(200, json={}),
    )
    with pytest.raises(MealieAuthError):
        client.delete_mealplan_entry("e-1")
    with pytest.raises(MealieApiError):
        client.delete_mealplan_entry("e-1")
    with pytest.raises(MealieUnreachableError):
        client.delete_mealplan_entry("e-1")
    assert len(calls) == 3


def test_fake_mealie_records_deletes_and_still_rejects_unknown_paths() -> None:
    fake = FakeMealie()
    entry = fake.add_mealplan(DAY)
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    client.delete_mealplan_entry(entry.id)
    assert fake.mealplans == []
    assert [r.method for r in fake.writes] == ["DELETE"]
    client.delete_mealplan_entry(entry.id)
    with pytest.raises(AssertionError):
        client._http.delete("api/households/other/1")


def test_create_shopping_list_reads_back_the_id() -> None:
    client, calls = _scripted(httpx.Response(201, json={"id": "l-1", "name": "Plan"}))
    assert client.create_shopping_list("Plan") == ShoppingList("l-1", "Plan")
    assert calls[0].url.path == "/api/households/shopping/lists"
    assert json.loads(calls[0].content) == {"name": "Plan"}


def test_create_shopping_list_without_an_id_is_an_api_error() -> None:
    client, _ = _scripted(httpx.Response(201, json={"name": "Plan"}))
    with pytest.raises(MealieApiError):
        client.create_shopping_list("Plan")


def test_add_recipe_to_list_path_and_body() -> None:
    client, calls = _scripted(httpx.Response(200, json={}))
    client.add_recipe_to_list("l-1", "r-1")
    assert calls[0].url.path == "/api/households/shopping/lists/l-1/recipe/r-1"
    assert json.loads(calls[0].content) == {"recipeIncrementQuantity": 1}


def test_write_with_a_bad_key_is_an_auth_error() -> None:
    fake = FakeMealie()
    client = MealieClient(fake.base_url, "wrong", fake.transport)
    with pytest.raises(MealieAuthError):
        client.create_mealplan_entry(DAY, "dinner", title="x")


def test_write_500_is_an_api_error_and_is_not_retried() -> None:
    client, calls = _scripted(httpx.Response(500, text="boom"), httpx.Response(201, json={}))
    with pytest.raises(MealieApiError) as info:
        client.create_mealplan_entry(DAY, "dinner", recipe_id="r-1")
    assert info.value.status == 500
    assert len(calls) == 1


def test_write_503_is_not_retried() -> None:
    client, calls = _scripted(httpx.Response(503), httpx.Response(201, json={}))
    with pytest.raises(MealieApiError):
        client.create_shopping_list("Plan")
    assert len(calls) == 1


def test_write_transport_error_is_unreachable_and_not_retried() -> None:
    request = httpx.Request("POST", "https://m.example.com")
    client, calls = _scripted(httpx.ConnectError("down", request=request))
    with pytest.raises(MealieUnreachableError):
        client.add_recipe_to_list("l-1", "r-1")
    assert len(calls) == 1
