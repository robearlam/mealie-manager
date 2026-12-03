"""The client's parser, food, unit and parsed-ingredient calls (F53), and the fake's side."""

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from mealie_manager.clients.mealie import MealieApiError, MealieClient, MealieUnreachableError
from mealie_manager.domain.models import IngredientUpdate, NamedRef, ParsedIngredient
from tests.fakes.fake_mealie import FakeMealie, UnexpectedRequestError, slugify

Reply = Callable[[httpx.Request], httpx.Response]
SETTINGS = {"public": True, "locked": True, "disableAmount": True}


def _client(reply: Reply) -> MealieClient:
    return MealieClient("https://mealie.test", "key", httpx.MockTransport(reply))


def _recording(body: Any, seen: list[httpx.Request], status: int = 200) -> MealieClient:
    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, content=json.dumps(body))

    return _client(reply)


def _timeouts(request: httpx.Request) -> set[float]:
    return set(request.extensions["timeout"].values())


def test_parse_ingredients_sends_the_nlp_request_and_maps_the_reply() -> None:
    seen: list[httpx.Request] = []
    body = [
        {
            "ingredient": {
                "quantity": 2,
                "unit": {"name": "cup"},
                "food": {"id": "f1", "name": "flour"},
                "note": "sifted",
            }
        },
        {"ingredient": {"quantity": None, "unit": {"name": " "}, "food": None, "note": 3}},
    ]
    parsed = _recording(body, seen).parse_ingredients(["2 cups flour", "salt"])
    (request,) = seen
    assert (request.method, request.url.path) == ("POST", "/api/parser/ingredients")
    assert json.loads(request.content) == {"parser": "nlp", "ingredients": ["2 cups flour", "salt"]}
    assert _timeouts(request) == {30.0}
    assert parsed == (
        ParsedIngredient(2.0, NamedRef("cup"), NamedRef("flour", "f1"), "sifted"),
        ParsedIngredient(0.0, None, None, ""),
    )


@pytest.mark.parametrize(
    "body",
    [
        {},
        [],
        [{}, {}],
        [{"ingredient": None}],
        [{"ingredient": {"quantity": True}}],
        [{"ingredient": {"quantity": "2"}}],
        [{"ingredient": {"quantity": float("nan")}}],
        [{"ingredient": {"food": "flour"}}],
        [{"ingredient": {"unit": []}}],
    ],
)
def test_a_bad_parser_reply_is_an_api_error(body: Any) -> None:
    with pytest.raises(MealieApiError):
        _recording(body, []).parse_ingredients(["flour"])


@pytest.mark.parametrize("kind", ["food", "unit"])
def test_lists_skip_unusable_entries_and_create_returns_the_ref(kind: str) -> None:
    seen: list[httpx.Request] = []
    items = [{"id": "1", "name": "a"}, {"id": "", "name": "b"}, {"name": "c"}, "d"]
    listed = _recording({"items": items}, seen)
    assert getattr(listed, f"list_{kind}s")() == (NamedRef("a", "1"),)
    made = _recording({"id": "2", "name": "e"}, seen, 201)
    assert getattr(made, f"create_{kind}")("e") == NamedRef("e", "2")
    listing, creating = seen
    assert (listing.method, listing.url.path) == ("GET", f"/api/{kind}s")
    assert listing.url.params["perPage"] == "-1"
    assert (creating.method, creating.url.path) == ("POST", f"/api/{kind}s")
    assert json.loads(creating.content) == {"name": "e"}
    assert _timeouts(creating) == {30.0}


@pytest.mark.parametrize("body", [{"items": None}, [], {}])
def test_a_bad_food_list_is_an_api_error(body: Any) -> None:
    with pytest.raises(MealieApiError):
        _recording(body, []).list_foods()


@pytest.mark.parametrize("body", [{}, [], {"id": "1"}, {"name": "a"}, "a"])
def test_a_bad_create_reply_is_an_api_error(body: Any) -> None:
    with pytest.raises(MealieApiError):
        _recording(body, []).create_food("a")


@pytest.mark.parametrize("method", ["parse", "create", "patch"])
def test_writes_are_not_retried(method: str) -> None:
    seen: list[str] = []

    def reply(request: httpx.Request) -> httpx.Response:
        seen.append(request.method)
        if request.method == "GET":
            return httpx.Response(200, json={"recipeIngredient": [], "settings": {}})
        raise httpx.ConnectError("down", request=request)

    client = _client(reply)
    calls: dict[str, Callable[[], object]] = {
        "parse": lambda: client.parse_ingredients(["a"]),
        "create": lambda: client.create_unit("a"),
        "patch": lambda: client.save_parsed_ingredients("soup", []),
    }
    with pytest.raises(MealieUnreachableError):
        calls[method]()
    assert [m for m in seen if m != "GET"] == [{"patch": "PATCH"}.get(method, "POST")]


def _line(note: str, **extra: Any) -> dict[str, Any]:
    return {"referenceId": f"ref-{note}", "title": None, "food": None, "note": note, **extra}


def _recipe(lines: list[Any]) -> dict[str, Any]:
    return {"name": "Soup", "recipeIngredient": lines, "settings": SETTINGS}


def test_save_patches_only_lines_and_settings_and_keeps_everything_else() -> None:
    lines = [
        _line("2 cups flour", title="Base", originalText="", isFood=False),
        _line("salt", originalText="a pinch of salt", quantity=5, unit={"name": "g"}),
        _line("", originalText=""),
        _line("egg", food={"id": "e", "name": "egg"}),
    ]
    seen: list[httpx.Request] = []
    updates = [
        IngredientUpdate(
            0,
            "2 cups flour",
            ParsedIngredient(2.0, NamedRef("cup", "u"), NamedRef("flour", "f"), ""),
        ),
        IngredientUpdate(1, "salt", ParsedIngredient(1.0, NamedRef("pinch", "p"), None, "x")),
    ]
    _recording(_recipe(lines), seen).save_parsed_ingredients("soup", updates)
    read, patch = seen
    assert (read.method, patch.method) == ("GET", "PATCH")
    assert patch.url.path == "/api/recipes/soup"
    assert _timeouts(patch) == {30.0}
    body = json.loads(patch.content)
    assert set(body) == {"recipeIngredient", "settings"}
    assert body["settings"] == {**SETTINGS, "disableAmount": False}
    flour, salt, blank, egg = body["recipeIngredient"]
    assert flour == {
        **lines[0],
        "originalText": "2 cups flour",
        "quantity": 2.0,
        "unit": {"id": "u", "name": "cup"},
        "food": {"id": "f", "name": "flour"},
        "note": "",
    }
    assert salt == {**lines[1], "note": "salt", "unit": None, "food": None, "quantity": 0}
    assert [blank, egg] == lines[2:]


@pytest.mark.parametrize(
    ("body", "index"),
    [
        (_recipe([_line("changed")]), 0),
        (_recipe([_line("salt", food={"name": "salt"})]), 0),
        (_recipe(["salt"]), 0),
        (_recipe([]), 0),
        ({"recipeIngredient": None, "settings": {}}, 0),
        ({"recipeIngredient": [_line("salt")]}, 0),
    ],
)
def test_save_sends_no_patch_when_the_recipe_no_longer_matches(
    body: dict[str, Any], index: int
) -> None:
    seen: list[httpx.Request] = []
    update = IngredientUpdate(index, "salt", ParsedIngredient(0.0, None, None, "salt"))
    with pytest.raises(MealieApiError):
        _recording(body, seen).save_parsed_ingredients("soup", [update])
    assert [request.method for request in seen] == ["GET"]


@pytest.mark.parametrize(
    ("sent", "read"),
    [
        ("2026-12-03T11:02:54.002966Z", "2026-12-03T11:02:54.002966+00:00"),
        ("2026-12-03T11:02:54.002966+00:00", "2026-12-03T11:02:54.002966+00:00"),
        ("2026-12-03T11:02:54", "2026-12-03T11:02:54"),
        ("", None),
        (None, None),
    ],
)
def test_detail_and_list_read_date_updated_in_one_spelling(
    sent: str | None, read: str | None
) -> None:
    recipe = {"id": "1", "slug": "soup", "name": "Soup", "dateUpdated": sent}
    detail = _recording(recipe, []).get_recipe("soup")
    page = _recording({"items": [recipe], "total_pages": 1}, []).list_recipes(1)
    assert (detail.date_updated, page.items[0].date_updated) == (read, read)


def test_the_fake_parser_is_not_a_write_and_a_patch_bumps_date_updated() -> None:
    fake = FakeMealie()
    recipe = fake.add_recipe("Soup", ["salt"])
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    (parsed,) = client.parse_ingredients(["salt"])
    assert parsed == ParsedIngredient(0.0, None, None, "salt")
    assert fake.writes == []
    before = recipe.date_updated
    client.save_parsed_ingredients(slugify("Soup"), [IngredientUpdate(0, "salt", parsed)])
    assert recipe.date_updated != before
    assert client.get_recipe("soup").date_updated == recipe.date_updated
    assert client.create_food("Salt") == client.list_foods()[0]
    assert client.create_unit("g") == client.list_units()[0]
    with (
        httpx.Client(
            base_url=fake.base_url,
            transport=fake.transport,
            headers={"Authorization": f"Bearer {fake.api_key}"},
        ) as raw,
        pytest.raises(UnexpectedRequestError),
    ):
        raw.patch("/api/recipes/soup", json={"name": "x"})
