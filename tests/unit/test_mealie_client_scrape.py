import json
from pathlib import Path

import httpx
import pytest

from mealie_manager.clients.mealie import (
    MealieApiError,
    MealieAuthError,
    MealieClient,
    MealieError,
    MealieUnreachableError,
)
from mealie_manager.domain.models import IngredientLine, Nutrition
from tests.fakes.fake_mealie import FakeMealie, ScrapeResult

URL = "https://recipes.example.org/lentil-soup"
SRC = Path(__file__).resolve().parents[2] / "src" / "mealie_manager"
RECORDED = Path(__file__).resolve().parents[1] / "fakes" / "recorded"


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


def _page(name: str = "Lentil soup", ingredients: list[str] | None = None) -> ScrapeResult:
    return ScrapeResult(
        name, ["2 onions", "1 cup lentils"] if ingredients is None else ingredients, 4, URL
    )


def _fake_client(fake: FakeMealie) -> MealieClient:
    return MealieClient(fake.base_url, fake.api_key, fake.transport)


def test_scrape_posts_url_with_30s_timeout_and_returns_preview() -> None:
    body = {
        "name": "Soup",
        "recipeServings": 3.0,
        "recipeIngredient": [
            {"food": {"name": "onion"}, "note": "2 onions"},
            {"note": "", "display": "", "originalText": ""},
            {"note": "salt"},
        ],
    }
    client, calls = _scripted(httpx.Response(200, json=body))
    preview = client.test_scrape(URL)
    assert calls[0].method == "POST"
    assert calls[0].url.path == "/api/recipes/test-scrape-url"
    assert json.loads(calls[0].content) == {"url": URL, "useOpenAI": False}
    assert calls[0].extensions["timeout"]["read"] == 30.0
    assert preview.name == "Soup"
    assert preview.url == URL
    assert preview.servings == 3
    assert preview.ingredients == (
        IngredientLine("onion", "2 onions"),
        IngredientLine(None, "salt"),
    )


@pytest.mark.parametrize(
    ("extra", "expected"),
    [
        (
            {
                "nutrition": {
                    "@type": "NutritionInformation",
                    "calories": "270 calories",
                    "proteinContent": "12 g",
                }
            },
            Nutrition("270 calories", "12 g"),
        ),
        ({}, Nutrition()),
    ],
)
def test_scrape_reads_nutrition(extra: dict[str, object], expected: Nutrition) -> None:
    body = {"name": "Soup", "recipeIngredient": ["salt"], **extra}
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.test_scrape(URL).nutrition == expected


def test_scrape_servings_of_zero_is_none() -> None:
    body = {"name": "Soup", "recipeServings": 0, "recipeIngredient": [{"note": "salt"}]}
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.test_scrape(URL).servings is None


@pytest.mark.parametrize(
    ("fields", "servings"),
    [
        ({"recipeYield": ["4", "4 servings"]}, 4),
        ({"recipeYield": ["a pot", "6 servings"]}, 6),
        ({"recipeYield": "4.5"}, 4),
        ({"recipeYield": "0 servings"}, None),
        ({"recipeYield": ["0", "4"]}, None),
        ({"recipeYield": 4}, None),
        ({"recipeYield": {"value": 4}}, None),
        ({"recipeYield": [4]}, None),
        ({"recipeYield": []}, None),
        ({"recipeYield": "a big pot"}, None),
        ({"recipeYield": "1234567 servings"}, None),
        ({"recipeServings": 0.0, "recipeYield": "6 servings"}, 6),
        ({"recipeServings": 2.0, "recipeYield": "6 servings"}, 2),
    ],
)
def test_scrape_servings_fall_back_to_recipe_yield(
    fields: dict[str, object], servings: int | None
) -> None:
    body = {"name": "Soup", "recipeIngredient": ["salt"], **fields}
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.test_scrape(URL).servings == servings


def test_scrape_reads_plain_string_lines_trimmed() -> None:
    body = {
        "name": "Soup",
        "recipeIngredient": [
            "  2 onions ",
            {"food": {"name": "lentil"}, "note": "1 cup lentils"},
            "salt    to  taste",
        ],
    }
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.test_scrape(URL).ingredients == (
        IngredientLine(None, "2 onions"),
        IngredientLine("lentil", "1 cup lentils"),
        IngredientLine(None, "salt    to  taste"),
    )


def test_scrape_blank_string_lines_are_not_usable() -> None:
    body = {"name": "Soup", "recipeIngredient": ["", "   ", "pepper"]}
    client, _ = _scripted(httpx.Response(200, json=body))
    assert client.test_scrape(URL).ingredients == (IngredientLine(None, "pepper"),)


def test_recorded_v2_8_0_reply_parses_to_three_lines() -> None:
    recorded = RECORDED / "mealie_v2_8_0_test_scrape.json"
    body = json.loads(recorded.read_text())
    client, calls = _scripted(httpx.Response(200, content=recorded.read_bytes()))
    preview = client.test_scrape(URL)
    assert calls[0].url.path == "/api/recipes/test-scrape-url"
    assert preview.name == "Beef Stew"
    assert preview.servings == 6
    assert len(preview.ingredients) == 3
    assert preview.ingredients == tuple(
        IngredientLine(None, line) for line in body["recipeIngredient"]
    )


def _fake_http(fake: FakeMealie) -> httpx.Client:
    return httpx.Client(
        transport=fake.transport,
        base_url=fake.base_url,
        headers={"Authorization": f"Bearer {fake.api_key}"},
    )


def test_fake_scrape_returns_plain_strings_by_default() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    reply = _fake_http(fake).post("/api/recipes/test-scrape-url", json={"url": URL})
    assert reply.json()["recipeIngredient"] == ["2 onions", "1 cup lentils"]


def test_fake_object_entries_switch_still_parses() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    from_strings = _fake_client(fake).test_scrape(URL)
    fake.scrape_object_entries = True
    reply = _fake_http(fake).post("/api/recipes/test-scrape-url", json={"url": URL})
    assert all(isinstance(entry, dict) for entry in reply.json()["recipeIngredient"])
    assert _fake_client(fake).test_scrape(URL) == from_strings


def test_fake_recipe_detail_keeps_objects() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Lentil soup", ["2 onions"])
    reply = _fake_http(fake).get(f"/api/recipes/{recipe.slug}")
    assert all(isinstance(entry, dict) for entry in reply.json()["recipeIngredient"])


def test_recipe_detail_still_reads_objects() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Lentil soup", ["2 onions"], foods={"2 onions": "onion"})
    detail = _fake_client(fake).get_recipe(recipe.slug)
    assert detail.ingredients == (IngredientLine("onion", "2 onions"),)


@pytest.mark.parametrize(
    ("outcome", "error", "message"),
    [
        (httpx.Response(401), MealieAuthError, "Mealie rejected the API key (401)"),
        (httpx.Response(403), MealieAuthError, "Mealie rejected the API key (401)"),
        (httpx.Response(500), MealieApiError, "Mealie returned an error (500)"),
        (httpx.Response(400), MealieApiError, "Mealie returned an error (400)"),
        (httpx.Response(200, content=b"<html>"), MealieApiError, "Mealie returned an error (200)"),
        (httpx.Response(200, json=[1]), MealieApiError, "Mealie returned an error (200)"),
        (httpx.Response(200, json={"name": " "}), MealieApiError, "Mealie returned an error (200)"),
        (
            httpx.Response(200, json={"name": "x", "recipeIngredient": []}),
            MealieApiError,
            "Mealie returned an error (200)",
        ),
        (
            httpx.Response(200, json={"name": "x", "recipeIngredient": [{"note": ""}, 3]}),
            MealieApiError,
            "Mealie returned an error (200)",
        ),
        (
            httpx.Response(200, json={"name": "x", "recipeIngredient": ["", "  "]}),
            MealieApiError,
            "Mealie returned an error (200)",
        ),
        (
            httpx.ConnectError("no"),
            MealieUnreachableError,
            "Could not reach Mealie at https://m.example.com",
        ),
        (
            httpx.ReadTimeout("slow"),
            MealieUnreachableError,
            "Could not reach Mealie at https://m.example.com",
        ),
    ],
)
def test_scrape_failures_raise_mealie_errors(
    outcome: httpx.Response | Exception, error: type[MealieError], message: str
) -> None:
    client, _ = _scripted(outcome)
    with pytest.raises(error) as caught:
        client.test_scrape(URL)
    assert caught.value.user_message == message


def test_create_from_url_posts_body_and_returns_slug() -> None:
    client, calls = _scripted(httpx.Response(201, json="lentil-soup"))
    assert client.create_from_url(URL) == "lentil-soup"
    assert calls[0].method == "POST"
    assert calls[0].url.path == "/api/recipes/create/url"
    assert json.loads(calls[0].content) == {"url": URL, "includeTags": False}
    assert calls[0].extensions["timeout"]["read"] == 30.0
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("outcome", "error", "message"),
    [
        (httpx.Response(409), MealieApiError, "Mealie returned an error (409)"),
        (httpx.Response(400), MealieApiError, "Mealie returned an error (400)"),
        (httpx.Response(401), MealieAuthError, "Mealie rejected the API key (401)"),
        (httpx.Response(500), MealieApiError, "Mealie returned an error (500)"),
        (httpx.Response(201, json={"slug": "x"}), MealieApiError, "Mealie returned an error (201)"),
        (httpx.Response(201, json=""), MealieApiError, "Mealie returned an error (201)"),
        (httpx.Response(201, content=b"nope"), MealieApiError, "Mealie returned an error (201)"),
        (
            httpx.ConnectError("no"),
            MealieUnreachableError,
            "Could not reach Mealie at https://m.example.com",
        ),
    ],
)
def test_create_from_url_failures_raise_mealie_errors(
    outcome: httpx.Response | Exception, error: type[MealieError], message: str
) -> None:
    client, _ = _scripted(outcome)
    with pytest.raises(error) as caught:
        client.create_from_url(URL)
    assert caught.value.user_message == message


@pytest.mark.parametrize("first", [httpx.Response(503), httpx.ConnectError("no")])
def test_scrape_calls_are_not_retried(first: httpx.Response | Exception) -> None:
    good = httpx.Response(200, json={"name": "x", "recipeIngredient": [{"note": "a"}]})
    client, calls = _scripted(first, good)
    with pytest.raises(MealieError):
        client.test_scrape(URL)
    assert len(calls) == 1
    client, calls = _scripted(first, httpx.Response(201, json="x"))
    with pytest.raises(MealieError):
        client.create_from_url(URL)
    assert len(calls) == 1


def test_scrape_writes_nothing() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    preview = _fake_client(fake).test_scrape(URL)
    assert fake.writes == []
    assert len(fake.requests) == 1
    assert preview.name == "Lentil soup"
    assert preview.servings == 4
    assert fake.recipes == []


def test_create_from_url_is_one_write() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    assert _fake_client(fake).create_from_url(URL) == "lentil-soup"
    assert len(fake.writes) == 1
    assert len(fake.requests) == 1


def test_imported_recipe_has_org_url() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    client = _fake_client(fake)
    slug = client.create_from_url(URL)
    recipe = client.get_recipe(slug)
    assert recipe.org_url == URL
    assert [line.text for line in recipe.ingredients] == ["2 onions", "1 cup lentils"]


def test_unknown_url_is_400_on_both_calls() -> None:
    client = _fake_client(FakeMealie())
    for call in (client.test_scrape, client.create_from_url):
        with pytest.raises(MealieApiError) as caught:
            call(URL)
        assert caught.value.status == 400


def test_local_address_is_500_on_both_calls_and_creates_nothing() -> None:
    local = "http://host.docker.internal:8765/lentil-soup.html"
    fake = FakeMealie()
    fake.pages[local] = ScrapeResult("Lentil soup", ["2 onions"], 4, local)
    fake.mark_local("host.docker.internal")
    client = _fake_client(fake)
    for call in (client.test_scrape, client.create_from_url):
        with pytest.raises(MealieApiError) as caught:
            call(local)
        assert caught.value.status == 500
    assert fake.recipes == []


def test_wrong_key_is_401_on_both_calls() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    client = MealieClient(fake.base_url, "wrong", fake.transport)
    for call in (client.test_scrape, client.create_from_url):
        with pytest.raises(MealieAuthError):
            call(URL)


def test_empty_pages_return_200_from_the_fake_and_are_rejected_by_the_client() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page(ingredients=[])
    other = "https://recipes.example.org/nameless"
    fake.pages[other] = ScrapeResult("", ["salt"], None, other)
    client = _fake_client(fake)
    http = httpx.Client(
        transport=fake.transport,
        base_url=fake.base_url,
        headers={"Authorization": f"Bearer {fake.api_key}"},
    )
    for url in (URL, other):
        assert http.post("/api/recipes/test-scrape-url", json={"url": url}).status_code == 200
        with pytest.raises(MealieApiError) as caught:
            client.test_scrape(url)
        assert caught.value.status == 200
    with pytest.raises(MealieApiError) as caught:
        client.create_from_url(other)
    assert caught.value.status == 400


def test_duplicate_import_is_409_and_adds_no_recipe() -> None:
    fake = FakeMealie()
    fake.pages[URL] = _page()
    client = _fake_client(fake)
    client.create_from_url(URL)
    with pytest.raises(MealieApiError) as caught:
        client.create_from_url(URL)
    assert caught.value.status == 409
    assert len(fake.recipes) == 1


def test_slug_collision_gets_a_suffix() -> None:
    fake = FakeMealie()
    fake.add_recipe("Lentil soup", ["lentils"])
    fake.pages[URL] = _page()
    assert _fake_client(fake).create_from_url(URL) == "lentil-soup-1"


def test_mealie_wire_names_stay_in_the_client() -> None:
    names = ("useOpenAI", "includeTags", "recipeIngredient", "recipeServings", "recipeYield")
    for path in SRC.rglob("*.py"):
        if path.name == "mealie.py" and path.parent.name == "clients":
            continue
        text = path.read_text()
        assert not [name for name in names if name in text], path
