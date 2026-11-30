import httpx
import pytest

from mealie_manager.clients.mealie import MealieClient, MealieError

pytestmark = pytest.mark.contract


def _recipe_count(http: httpx.Client) -> int:
    response = http.get("/api/recipes", params={"perPage": 1})
    response.raise_for_status()
    return int(response.json()["total"])


def test_test_scrape_reads_the_fixture_recipe_and_writes_nothing(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client, fixture_base_url: str
) -> None:
    url = f"{fixture_base_url}/lentil-soup.html"
    before = _recipe_count(mealie_http)
    with MealieClient(mealie_url, mealie_token) as client:
        preview = client.test_scrape(url)
    assert preview.name == "Contract Lentil Soup"
    assert preview.url == url
    texts = " ".join(line.text for line in preview.ingredients)
    assert "contract onions" in texts
    assert "contract lentils" in texts
    assert _recipe_count(mealie_http) == before


def test_test_scrape_of_a_page_without_a_recipe_raises_mealie_error(
    mealie_url: str, mealie_token: str, fixture_base_url: str
) -> None:
    with MealieClient(mealie_url, mealie_token) as client, pytest.raises(MealieError):
        client.test_scrape(f"{fixture_base_url}/no-recipe.html")


def test_create_from_url_imports_and_sets_org_url(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client, fixture_base_url: str
) -> None:
    url = f"{fixture_base_url}/lentil-soup.html"
    with MealieClient(mealie_url, mealie_token) as client:
        slug = client.create_from_url(url)
    stored = mealie_http.get(f"/api/recipes/{slug}")
    stored.raise_for_status()
    body = stored.json()
    assert body["orgURL"] == url
    notes = " ".join(
        str(line.get("note") or line.get("display", "")) for line in body["recipeIngredient"]
    )
    assert "contract lentils" in notes


def test_create_from_url_twice_raises_mealie_error(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client, fixture_base_url: str
) -> None:
    url = f"{fixture_base_url}/lentil-soup.html"
    with MealieClient(mealie_url, mealie_token) as client:
        client.create_from_url(url)
        with pytest.raises(MealieError):
            client.create_from_url(url)
