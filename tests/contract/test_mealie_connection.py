import httpx
import pytest

from mealie_manager.clients.mealie import (
    MealieAuthError,
    MealieClient,
    MealieUnreachableError,
)
from mealie_manager.domain.models import major_version

pytestmark = pytest.mark.contract


def test_about_reports_a_v2_or_later_version(mealie_url: str, mealie_token: str) -> None:
    with MealieClient(mealie_url, mealie_token) as client:
        major = major_version(client.about().version)
    assert major is not None
    assert major >= 2


def test_recipe_count_is_a_non_negative_int(mealie_url: str, mealie_token: str) -> None:
    with MealieClient(mealie_url, mealie_token) as client:
        count = client.recipe_count()
    assert isinstance(count, int)
    assert count >= 0


def test_recipe_count_matches_the_library(
    mealie_url: str, mealie_token: str, mealie_http: httpx.Client
) -> None:
    listed = mealie_http.get("/api/recipes", params={"perPage": 1}).json()["total"]
    with MealieClient(mealie_url, mealie_token) as client:
        assert client.recipe_count() == listed


def test_bad_key_is_an_auth_error(mealie_url: str) -> None:
    with MealieClient(mealie_url, "not-a-real-token") as client:
        client.about()  # public in real Mealie: answers even with a bad key
        with pytest.raises(MealieAuthError):
            client.recipe_count()


def test_unroutable_url_is_unreachable() -> None:
    with (
        MealieClient("http://127.0.0.1:1", "k") as client,
        pytest.raises(MealieUnreachableError),
    ):
        client.about()
