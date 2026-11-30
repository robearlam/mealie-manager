"""Scrape contract tests.

Real Mealie v2.8.0 refuses to fetch private and local addresses (SSRF protection): both
``test-scrape-url`` and ``create/url`` answer 500 for the local fixture page server. So these
tests assert that refusal and that nothing is created. The happy paths (preview, import, org
URL, duplicate) are covered against ``FakeMealie`` in ``tests/unit/test_mealie_client_scrape.py``
(ADR-005).
"""

import httpx
import pytest

from mealie_manager.clients.mealie import MealieApiError, MealieClient

pytestmark = pytest.mark.contract


def _recipe_count(http: httpx.Client) -> int:
    response = http.get("/api/recipes", params={"perPage": 1})
    response.raise_for_status()
    return int(response.json()["total"])


@pytest.mark.parametrize("page", ["lentil-soup.html", "no-recipe.html"])
def test_test_scrape_of_a_local_address_is_refused_with_500(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client, fixture_base_url: str, page: str
) -> None:
    before = _recipe_count(mealie_http)
    with MealieClient(mealie_url, mealie_token) as client, pytest.raises(MealieApiError) as caught:
        client.test_scrape(f"{fixture_base_url}/{page}")
    assert caught.value.status == 500
    assert _recipe_count(mealie_http) == before


@pytest.mark.parametrize("page", ["lentil-soup.html", "no-recipe.html"])
def test_create_from_url_of_a_local_address_is_refused_with_500_and_creates_nothing(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client, fixture_base_url: str, page: str
) -> None:
    before = _recipe_count(mealie_http)
    with MealieClient(mealie_url, mealie_token) as client, pytest.raises(MealieApiError) as caught:
        client.create_from_url(f"{fixture_base_url}/{page}")
    assert caught.value.status == 500
    assert _recipe_count(mealie_http) == before
