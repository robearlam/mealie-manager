"""Parsing an imported recipe's ingredients against ``FakeMealie`` (F53, ADR-021)."""

from collections.abc import Iterator

import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.domain.models import NamedRef, ParsedIngredient, RecipeDetail
from mealie_manager.services.ingredient_parsing import parse_imported
from tests.fakes.fake_mealie import FakeMealie, FakeRecipe

FLOUR = "2 cups flour"
MORE = "1 cup Flour, extra"


@pytest.fixture
def client(fake_mealie: FakeMealie) -> Iterator[MealieClient]:
    with MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport) as found:
        yield found


def _recipe(fake: FakeMealie, *lines: str) -> FakeRecipe:
    fake.parse_as(FLOUR, quantity=2, unit="cup", food="flour", note="")
    fake.parse_as(MORE, quantity=1, unit="Cup", food="Flour", note="extra")
    return fake.add_recipe("Bread", list(lines))


def _paths(fake: FakeMealie, method: str) -> list[str]:
    return [r.url.path for r in fake.requests if r.method == method]


def test_one_create_for_two_lines_naming_one_food_and_unit(
    fake_mealie: FakeMealie, client: MealieClient
) -> None:
    recipe = _recipe(fake_mealie, FLOUR, "", MORE)
    outcome = parse_imported(client, client.get_recipe(recipe.slug))
    assert not outcome.failed
    assert (fake_mealie.food_names, fake_mealie.unit_names) == (["flour"], ["cup"])
    assert _paths(fake_mealie, "GET").count("/api/foods") == 1
    assert _paths(fake_mealie, "GET").count("/api/units") == 1
    assert [line.food_name for line in outcome.detail.ingredients] == ["flour", None, "flour"]
    assert outcome.detail.date_updated == recipe.date_updated


def test_existing_names_match_whatever_their_case(
    fake_mealie: FakeMealie, client: MealieClient
) -> None:
    recipe = _recipe(fake_mealie, FLOUR)
    fake_mealie.add_food("FLOUR")
    fake_mealie.add_unit("Cup")
    parse_imported(client, client.get_recipe(recipe.slug))
    (line,) = fake_mealie.ingredient_lines(recipe)
    assert (line.food, line.unit) == ("FLOUR", "Cup")
    assert "/api/foods" not in _paths(fake_mealie, "POST")
    assert "/api/units" not in _paths(fake_mealie, "POST")


class WithIds(MealieClient):
    """A parser reply whose food and unit already have ids."""

    def parse_ingredients(self, lines: object) -> tuple[ParsedIngredient, ...]:
        return (ParsedIngredient(1.0, NamedRef("g", "u1"), NamedRef("rye", "f1"), ""),)


def test_a_ref_with_an_id_is_used_with_no_list_call(fake_mealie: FakeMealie) -> None:
    recipe = fake_mealie.add_recipe("Bread", ["1 g rye"])
    with WithIds(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport) as client:
        assert not parse_imported(client, client.get_recipe(recipe.slug)).failed
    assert not {"/api/foods", "/api/units"} & {r.url.path for r in fake_mealie.requests}
    assert recipe.entries is not None
    assert recipe.entries[0]["food"] == {"id": "f1", "name": "rye"}


def test_a_line_with_no_food_creates_no_unit(fake_mealie: FakeMealie, client: MealieClient) -> None:
    fake_mealie.parse_as("a pinch", quantity=1, unit="pinch", food=None, note="")
    recipe = fake_mealie.add_recipe("Bread", ["a pinch"])
    assert not parse_imported(client, client.get_recipe(recipe.slug)).failed
    assert fake_mealie.unit_names == []
    (line,) = fake_mealie.ingredient_lines(recipe)
    assert (line.quantity, line.unit, line.food, line.note) == (0, None, None, "a pinch")


def test_nothing_to_parse_makes_no_request(fake_mealie: FakeMealie, client: MealieClient) -> None:
    recipe = fake_mealie.add_recipe("Bread", ["flour", "  "], foods={"flour": "flour"})
    detail = client.get_recipe(recipe.slug)
    before = len(fake_mealie.requests)
    outcome = parse_imported(client, detail)
    assert (outcome.detail, outcome.failed) == (detail, False)
    assert len(fake_mealie.requests) == before


def _assert_unchanged(
    fake: FakeMealie,
    recipe: FakeRecipe,
    detail: RecipeDetail,
    client: MealieClient,
    caplog: pytest.LogCaptureFixture,
    error: str,
) -> None:
    before = recipe.date_updated
    with caplog.at_level("WARNING"):
        outcome = parse_imported(client, detail)
    assert (outcome.detail, outcome.failed) == (detail, True)
    assert (recipe.entries, recipe.date_updated) == (None, before)
    (record,) = [r for r in caplog.records if r.name.endswith("ingredient_parsing")]
    assert record.getMessage() == f"Ingredient parsing failed: error={error}"
    assert record.exc_info is None


@pytest.mark.parametrize(
    ("method", "path", "status", "error"),
    [
        ("POST", "/api/parser/ingredients", 500, "MealieApiError"),
        ("POST", "/api/parser/ingredients", 401, "MealieAuthError"),
        ("GET", "/api/foods", 500, "MealieApiError"),
        ("POST", "/api/foods", 500, "MealieApiError"),
        ("GET", "/api/units", 500, "MealieApiError"),
        ("POST", "/api/units", 500, "MealieApiError"),
        ("PATCH", "/api/recipes/bread", 500, "MealieApiError"),
    ],
)
def test_a_failing_step_leaves_the_recipe_unchanged_and_is_not_retried(
    fake_mealie: FakeMealie,
    client: MealieClient,
    caplog: pytest.LogCaptureFixture,
    method: str,
    path: str,
    status: int,
    error: str,
) -> None:
    recipe = _recipe(fake_mealie, FLOUR)
    detail = client.get_recipe(recipe.slug)
    fake_mealie.fail_request(method, path, status)
    _assert_unchanged(fake_mealie, recipe, detail, client, caplog, error)
    sent = [r for r in fake_mealie.requests if (r.method, r.url.path) == (method, path)]
    assert len(sent) == 1


def test_an_unreachable_mealie_is_a_failed_parse(
    fake_mealie: FakeMealie, client: MealieClient, caplog: pytest.LogCaptureFixture
) -> None:
    recipe = _recipe(fake_mealie, FLOUR)
    detail = client.get_recipe(recipe.slug)
    with MealieClient(
        "https://elsewhere.example.org", fake_mealie.api_key, fake_mealie.transport
    ) as away:
        _assert_unchanged(fake_mealie, recipe, detail, away, caplog, "MealieUnreachableError")


class SecondReadFails(MealieClient):
    """The save works; reading the recipe back for the cache does not."""

    fake: FakeMealie

    def save_parsed_ingredients(self, slug: str, updates: object) -> None:
        super().save_parsed_ingredients(slug, updates)  # type: ignore[arg-type]  # test stub
        self.fake.fail_detail_on(slug)


def test_only_the_second_read_failing_keeps_the_earlier_detail(fake_mealie: FakeMealie) -> None:
    recipe = _recipe(fake_mealie, FLOUR)
    with SecondReadFails(
        fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport
    ) as client:
        client.fake = fake_mealie
        detail = client.get_recipe(recipe.slug)
        outcome = parse_imported(client, detail)
    assert (outcome.detail, outcome.failed) == (detail, False)
    assert fake_mealie.ingredient_lines(recipe)[0].food == "flour"


def test_a_transport_failure_never_logs_the_url(
    fake_mealie: FakeMealie, client: MealieClient, caplog: pytest.LogCaptureFixture
) -> None:
    detail = client.get_recipe(_recipe(fake_mealie, FLOUR).slug)

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("secret detail", request=request)

    with (
        MealieClient(fake_mealie.base_url, "key", httpx.MockTransport(refuse)) as down,
        caplog.at_level("WARNING"),
    ):
        assert parse_imported(down, detail).failed
    assert fake_mealie.base_url not in caplog.text
    assert "secret detail" not in caplog.text
    assert "Bread" not in caplog.text
