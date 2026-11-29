import httpx
import pytest

from mealie_manager.clients.mealie import (
    MealieApiError,
    MealieAuthError,
    MealieClient,
    MealieUnreachableError,
    MealieVersionError,
    check_version,
)
from mealie_manager.domain.models import MealieAbout, major_version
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
        client.about()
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
