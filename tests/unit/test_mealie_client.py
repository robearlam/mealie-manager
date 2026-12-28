from datetime import date, timedelta

import httpx
import pytest

from mealie_manager.clients.mealie import (
    MealieApiError,
    MealieAuthError,
    MealieClient,
    MealieError,
    MealieRedirectError,
    MealieUnreachableError,
    MealieVersionError,
    check_version,
)
from mealie_manager.domain.models import MealieAbout, MealplanEntry, Nutrition, major_version
from tests.fakes.fake_mealie import FakeMealie


def _client(fake: FakeMealie, key: str | None = None, base_url: str | None = None) -> MealieClient:
    return MealieClient(base_url or fake.base_url, key or fake.api_key, fake.transport)


def _scripted(
    *outcomes: httpx.Response | Exception, base_url: str = "https://m.example.com"
) -> tuple[MealieClient, list[httpx.Request]]:
    calls: list[httpx.Request] = []
    queue = list(outcomes)

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return MealieClient(base_url, "k", httpx.MockTransport(handle)), calls


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (
            {"nutrition": {"calories": "412 kcal", "proteinContent": "31.5 g"}},
            Nutrition("412 kcal", "31.5 g"),
        ),
        ({"nutrition": {"calories": 412, "proteinContent": 31.5}}, Nutrition("412", "31.5")),
        ({"nutrition": {"calories": "", "proteinContent": None}}, Nutrition()),
        ({"nutrition": {"calories": True, "proteinContent": ["9"]}}, Nutrition()),
        ({"nutrition": "412 kcal"}, Nutrition()),
        ({"nutrition": None}, Nutrition()),
        ({}, Nutrition()),
    ],
)
def test_get_recipe_reads_nutrition(extra: dict[str, object], expected: Nutrition) -> None:
    body = {"id": "r1", "slug": "soup", "name": "Soup", **extra}
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.get_recipe("soup").nutrition == expected


def test_about_returns_version() -> None:
    with _client(FakeMealie(version="v2.8.0")) as client:
        assert client.about() == MealieAbout(version="v2.8.0")


@pytest.mark.parametrize("count", [0, 2, 150])
def test_recipe_count_uses_total(count: int) -> None:
    fake = FakeMealie()
    for index in range(count):
        fake.add_recipe(f"Dish {index}", ["x"])
    with _client(fake) as client:
        assert client.recipe_count() == count
    assert fake.requests[-1].url.params["perPage"] == "1"


def test_authorization_header_is_bearer() -> None:
    fake = FakeMealie(api_key="secret-abc")
    with _client(fake) as client:
        client.about()
    assert fake.requests[0].headers["Authorization"] == "Bearer secret-abc"


def test_wrong_key_is_auth_error() -> None:
    with _client(FakeMealie(), key="wrong") as client, pytest.raises(MealieAuthError) as info:
        client.recipe_count()
    assert info.value.user_message == "Mealie rejected the API key (401)"
    assert "wrong" not in str(info.value)


def test_403_is_auth_error() -> None:
    client, _ = _scripted(httpx.Response(403))
    with pytest.raises(MealieAuthError):
        client.about()


def test_foreign_host_is_unreachable() -> None:
    url = "https://nowhere.example.org"
    with _client(FakeMealie(), base_url=url) as client, pytest.raises(MealieUnreachableError) as e:
        client.about()
    assert e.value.user_message == f"Could not reach Mealie at {url}"


def test_500_is_api_error_with_status() -> None:
    client, _ = _scripted(httpx.Response(500, text="boom"))
    with pytest.raises(MealieApiError) as info:
        client.about()
    assert info.value.status == 500
    assert info.value.user_message == "Mealie returned an error (500)"


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>"),
        httpx.Response(200, json={"nope": 1}),
        httpx.Response(200, json=["list"]),
    ],
)
def test_malformed_body_is_api_error(response: httpx.Response) -> None:
    client, _ = _scripted(response)
    with pytest.raises(MealieApiError):
        client.about()


def test_recipe_count_without_total_is_api_error() -> None:
    client, _ = _scripted(httpx.Response(200, json={"items": []}))
    with pytest.raises(MealieApiError):
        client.recipe_count()


def test_503_then_200_is_retried_once() -> None:
    client, calls = _scripted(httpx.Response(503), httpx.Response(200, json={"version": "v2.0.0"}))
    assert client.about().version == "v2.0.0"
    assert len(calls) == 2


def test_503_twice_fails_after_one_retry() -> None:
    client, calls = _scripted(httpx.Response(503), httpx.Response(503))
    with pytest.raises(MealieApiError) as info:
        client.about()
    assert info.value.status == 503
    assert len(calls) == 2


def test_connect_error_is_retried_once() -> None:
    request = httpx.Request("GET", "https://m.example.com")
    client, calls = _scripted(
        httpx.ConnectError("down", request=request),
        httpx.Response(200, json={"version": "v2.0.0"}),
    )
    assert client.about().version == "v2.0.0"
    assert len(calls) == 2


def test_timeout_is_unreachable() -> None:
    request = httpx.Request("GET", "https://m.example.com")
    client, _ = _scripted(httpx.ReadTimeout("slow", request=request))
    with pytest.raises(MealieUnreachableError):
        client.about()


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [
        ("https://host/mealie", "https://host/mealie/api/app/about"),
        ("https://host/mealie/", "https://host/mealie/api/app/about"),
        ("https://host", "https://host/api/app/about"),
    ],
)
def test_sub_path_is_kept(base_url: str, expected: str) -> None:
    client, calls = _scripted(httpx.Response(200, json={"version": "v2.0.0"}), base_url=base_url)
    client.about()
    assert str(calls[0].url) == expected


def test_list_recipes_maps_summaries_and_asks_for_100() -> None:
    fake = FakeMealie()
    for index in range(3):
        fake.add_recipe(f"Dish {index}", ["x"])
    with _client(fake) as client:
        page = client.list_recipes(1)
    assert (page.page, page.total_pages) == (1, 1)
    assert [item.name for item in page.items] == ["Dish 0", "Dish 1", "Dish 2"]
    assert page.items[0].date_updated == "2026-01-01T00:00:00+00:00"
    params = fake.requests[-1].url.params
    assert (params["page"], params["perPage"], params["orderBy"]) == ("1", "100", "dateUpdated")


def test_list_recipes_reports_total_pages() -> None:
    fake = FakeMealie()
    for index in range(101):
        fake.add_recipe(f"Dish {index}", ["x"])
    with _client(fake) as client:
        assert client.list_recipes(1).total_pages == 2
        assert len(client.list_recipes(2).items) == 1


@pytest.mark.parametrize(
    "body",
    [
        {"total_pages": 1},
        {"items": "x", "total_pages": 1},
        {"items": []},
        {"items": [], "total_pages": "1"},
    ],
)
def test_list_recipes_malformed_body_is_api_error(body: dict[str, object]) -> None:
    client, _ = _scripted(httpx.Response(200, json=body))
    with pytest.raises(MealieApiError):
        client.list_recipes(1)


@pytest.mark.parametrize(
    "bad",
    [{"slug": "a", "name": "A"}, {"id": "1", "name": "A"}, {"id": "1", "slug": "a"}, "x"],
)
def test_list_recipes_skips_a_malformed_entry_and_counts_it(bad: object) -> None:
    good = {"id": "1", "slug": "a", "name": "A"}
    other = {"id": "2", "slug": "b", "name": "B"}
    body = {"items": [good, bad, other], "total_pages": 1}
    client, _ = _scripted(httpx.Response(200, json=body))
    page = client.list_recipes(1)
    assert [item.id for item in page.items] == ["1", "2"]
    assert page.skipped == 1


@pytest.mark.parametrize("status", [301, 307])
def test_redirect_is_not_followed(status: int) -> None:
    client, calls = _scripted(
        httpx.Response(status, headers={"Location": "https://m.example.com/elsewhere"})
    )
    with pytest.raises(MealieRedirectError) as info:
        client.about()
    assert len(calls) == 1
    assert info.value.user_message == (
        f"Mealie redirected the request ({status}) — check the URL, including http or https"
    )
    assert "elsewhere" not in info.value.user_message


def test_redirect_on_delete_is_redirect_error() -> None:
    client, _ = _scripted(httpx.Response(302))
    with pytest.raises(MealieRedirectError):
        client.delete_mealplan_entry("1")


@pytest.mark.parametrize(
    "error",
    [
        MealieAuthError(403),
        MealieUnreachableError("https://m.example.com"),
        MealieVersionError("v1.0.0"),
        MealieRedirectError(301),
        MealieApiError(500, "detail"),
    ],
)
def test_user_message_is_the_exception_text(error: MealieError) -> None:
    assert error.user_message == str(error)


def test_get_recipe_maps_detail() -> None:
    fake = FakeMealie()
    fake.add_recipe(
        "Soup",
        ["2 red onions", "salt"],
        servings=4,
        org_url="https://x.test/soup",
        foods={"2 red onions": "Red Onion"},
    )
    with _client(fake) as client:
        detail = client.get_recipe("soup")
    assert (detail.slug, detail.name, detail.servings) == ("soup", "Soup", 4)
    assert detail.org_url == "https://x.test/soup"
    assert [(line.food_name, line.text) for line in detail.ingredients] == [
        ("Red Onion", "2 red onions"),
        (None, "salt"),
    ]


def test_get_recipe_zero_servings_and_empty_url_become_none() -> None:
    fake = FakeMealie()
    fake.add_recipe("Soup", [])
    with _client(fake) as client:
        detail = client.get_recipe("soup")
    assert (detail.servings, detail.org_url, detail.ingredients) == (None, None, ())


@pytest.mark.parametrize(
    ("raw", "expected"),
    [(3.0, 3), (4, 4), (2.5, 2), (0.5, None), (0.0, None), (-2.0, None), (True, None), ("3", None)],
)
def test_get_recipe_servings_accepts_mealie_floats(raw: object, expected: int | None) -> None:
    """Real Mealie v2.8 sends recipeServings as a float (seen in the contract run)."""
    body = {
        "id": "r1",
        "slug": "soup",
        "name": "Soup",
        "recipeServings": raw,
        "recipeIngredient": [],
    }
    client, _ = _scripted(httpx.Response(200, json=body))
    with client:
        assert client.get_recipe("soup").servings == expected


def test_get_recipe_text_falls_back_through_display_and_original() -> None:
    body = {
        "id": "1",
        "slug": "a",
        "name": "A",
        "recipeIngredient": [
            {"food": None, "note": "", "display": "1 cup rice", "originalText": "x"},
            {"food": {"name": None}, "note": None, "display": None, "originalText": "beans"},
            "junk",
        ],
    }
    client, _ = _scripted(httpx.Response(200, json=body))
    detail = client.get_recipe("a")
    assert [(line.food_name, line.text) for line in detail.ingredients] == [
        (None, "1 cup rice"),
        (None, "beans"),
        (None, ""),
    ]


def test_get_recipe_unknown_slug_is_404_api_error() -> None:
    with _client(FakeMealie()) as client, pytest.raises(MealieApiError) as info:
        client.get_recipe("nope")
    assert info.value.status == 404


@pytest.mark.parametrize("body", [{"slug": "a", "name": "A"}, {"id": "1", "slug": "a"}])
def test_get_recipe_missing_identity_is_api_error(body: dict[str, str]) -> None:
    client, _ = _scripted(httpx.Response(200, json=body))
    with pytest.raises(MealieApiError):
        client.get_recipe("a")


def test_mealplans_sends_range_and_maps_entries() -> None:
    fake = FakeMealie()
    soup = fake.add_recipe("Soup", ["leek"])
    fake.add_mealplan(date(2026, 12, 2), recipe=soup)
    fake.add_mealplan(date(2026, 12, 14), title="Leftovers: Soup", entry_type="lunch")
    fake.add_mealplan(date(2026, 12, 20), recipe=soup)
    with _client(fake) as client:
        entries = client.mealplans(date(2026, 12, 2), date(2026, 12, 14))
    params = fake.requests[-1].url.params
    assert fake.requests[-1].url.path == "/api/households/mealplans"
    assert (params["start_date"], params["end_date"], params["perPage"]) == (
        "2026-12-02",
        "2026-12-14",
        "100",
    )
    assert entries == (
        MealplanEntry(date(2026, 12, 2), "dinner", soup.id, None),
        MealplanEntry(date(2026, 12, 14), "lunch", None, "Leftovers: Soup"),
    )


def test_about_is_public_like_real_mealie() -> None:
    """Real Mealie answers /api/app/about without a valid token (seen in the contract run)."""
    with _client(FakeMealie(), key="wrong") as client:
        assert client.about() == MealieAbout(version="v2.8.0")


def test_mealplans_asks_for_date_order_and_sorts_by_date() -> None:
    """Real Mealie's default order is not by date, so the client asks for it and sorts."""
    items = [
        {"date": "2026-12-04", "entryType": "dinner", "title": "b", "recipeId": None},
        {"date": "2026-12-02", "entryType": "dinner", "title": "a", "recipeId": None},
    ]
    client, calls = _scripted(httpx.Response(200, json={"items": items, "total_pages": 1}))
    with client:
        entries = client.mealplans(date(2026, 12, 1), date(2026, 12, 5))
    assert [entry.date for entry in entries] == [date(2026, 12, 2), date(2026, 12, 4)]
    params = calls[0].url.params
    assert (params["orderBy"], params["orderDirection"]) == ("date", "asc")


def test_mealplans_merges_every_page() -> None:
    fake = FakeMealie()
    for offset in range(150):
        fake.add_mealplan(date(2026, 1, 1) + timedelta(days=offset), title=f"n{offset}")
    with _client(fake) as client:
        entries = client.mealplans(date(2026, 1, 1), date(2026, 12, 31))
    assert len(entries) == 150
    assert [r.url.params["page"] for r in fake.requests] == ["1", "2"]


def test_mealplans_empty_result_is_an_empty_tuple() -> None:
    with _client(FakeMealie()) as client:
        assert client.mealplans(date(2026, 12, 1), date(2026, 12, 2)) == ()


@pytest.mark.parametrize(
    "item",
    [{"entryType": "dinner"}, {"date": 5}, {"date": "not-a-date"}, "oops"],
)
def test_mealplans_malformed_item_is_api_error(item: object) -> None:
    body = {"items": [item], "total_pages": 1}
    client, _ = _scripted(httpx.Response(200, json=body))
    with pytest.raises(MealieApiError):
        client.mealplans(date(2026, 12, 1), date(2026, 12, 2))


@pytest.mark.parametrize(
    "body", [{"total_pages": 1}, {"items": []}, {"items": [], "total_pages": "x"}]
)
def test_mealplans_malformed_page_is_api_error(body: dict[str, object]) -> None:
    client, _ = _scripted(httpx.Response(200, json=body))
    with pytest.raises(MealieApiError):
        client.mealplans(date(2026, 12, 1), date(2026, 12, 2))


def test_mealplans_datetime_string_uses_its_date_part_and_blank_recipe_id_is_none() -> None:
    item = {"date": "2026-12-05T00:00:00", "entryType": "dinner", "recipeId": "", "title": ""}
    client, _ = _scripted(httpx.Response(200, json={"items": [item], "total_pages": 1}))
    assert client.mealplans(date(2026, 12, 1), date(2026, 12, 9)) == (
        MealplanEntry(date(2026, 12, 5), "dinner", None, None),
    )


def test_mealplans_wrong_key_is_auth_error() -> None:
    with _client(FakeMealie(), key="wrong") as client, pytest.raises(MealieAuthError):
        client.mealplans(date(2026, 12, 1), date(2026, 12, 2))


@pytest.mark.parametrize(
    ("version", "major"),
    [("v2.8.0", 2), ("2.8.0", 2), ("v10.0.0", 10), ("v1.12.0", 1), ("nightly", None), ("", None)],
)
def test_major_version(version: str, major: int | None) -> None:
    assert major_version(version) == major


def test_check_version_rejects_old_and_accepts_unparseable() -> None:
    with pytest.raises(MealieVersionError) as info:
        check_version(MealieAbout("v1.12.0"))
    assert info.value.user_message == "Mealie v2 or later is required (found v1.12.0)"
    check_version(MealieAbout("v2.0.0"))
    check_version(MealieAbout("nightly"))
