"""Contract-test harness: a real, pinned Mealie reached through ``MEALIE_TEST_URL``.

Without ``MEALIE_TEST_URL`` the tests skip, or fail when ``MEALIE_TEST_REQUIRED=1``. The harness
logs in as Mealie's default admin, creates an API token, and after each test deletes only the
recipes, meal plans and shopping lists the test created.
"""

import os
from collections.abc import Iterator

import httpx
import pytest

from tests.contract.gate import contract_gate

ADMIN_USER = os.environ.get("MEALIE_TEST_USER", "changeme@example.com")
ADMIN_PASSWORD = os.environ.get("MEALIE_TEST_PASSWORD", "MyPassword")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "tests/contract" in item.nodeid.replace("\\", "/"):
            item.add_marker(pytest.mark.contract)


@pytest.fixture(scope="session", autouse=True)
def _contract_gate() -> None:
    gate = contract_gate(os.environ)
    if gate == "skip":
        pytest.skip("MEALIE_TEST_URL is not set")
    if gate == "fail":
        pytest.fail("MEALIE_TEST_REQUIRED=1 but MEALIE_TEST_URL is not set")


@pytest.fixture(scope="session")
def mealie_url(_contract_gate: None) -> str:
    return os.environ["MEALIE_TEST_URL"].rstrip("/")


@pytest.fixture(scope="session")
def mealie_token(mealie_url: str) -> str:
    """Log in as the default admin and create an API token."""
    with httpx.Client(base_url=mealie_url, timeout=30.0) as http:
        login = http.post(
            "/api/auth/token", data={"username": ADMIN_USER, "password": ADMIN_PASSWORD}
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        created = http.post("/api/users/api-tokens", json={"name": "mm-contract"}, headers=headers)
        created.raise_for_status()
        return str(created.json()["token"])


_COLLECTIONS = {
    "recipes": ("/api/recipes", "slug"),
    "mealplans": ("/api/households/mealplans", "id"),
    "lists": ("/api/households/shopping/lists", "id"),
}


def _ids(http: httpx.Client, path: str, key: str) -> set[str]:
    response = http.get(path, params={"perPage": -1})
    response.raise_for_status()
    return {str(item[key]) for item in response.json().get("items", [])}


@pytest.fixture
def mealie_http(mealie_url: str, mealie_token: str) -> Iterator[httpx.Client]:
    """An authenticated client; resources the test creates are deleted afterwards."""
    with httpx.Client(
        base_url=mealie_url,
        headers={"Authorization": f"Bearer {mealie_token}"},
        timeout=30.0,
    ) as http:
        before = {name: _ids(http, path, key) for name, (path, key) in _COLLECTIONS.items()}
        yield http
        for name, (path, key) in _COLLECTIONS.items():
            for item_id in _ids(http, path, key) - before[name]:
                http.delete(f"{path}/{item_id}")
