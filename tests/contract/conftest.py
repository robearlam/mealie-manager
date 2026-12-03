"""Contract-test harness: a real, pinned Mealie reached through ``MEALIE_TEST_URL``.

Without ``MEALIE_TEST_URL`` the tests skip, or fail when ``MEALIE_TEST_REQUIRED=1``. The harness
logs in as Mealie's default admin, creates an API token, and after each test deletes only the
recipes, foods, units, meal plans and shopping lists the test created.
"""

import os
import threading
from collections.abc import Iterator
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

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


PAGES_DIR = Path(__file__).parent / "pages"


class _QuietHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(PAGES_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        pass


@pytest.fixture(scope="session")
def fixture_base_url(_contract_gate: None) -> Iterator[str]:
    """Serve ``tests/contract/pages/`` so Mealie can scrape it; yield its base URL.

    The port comes from ``MEALIE_TEST_FIXTURE_BASE_URL``, which must be reachable from Mealie.
    Only the scrape tests need it, and only the deployer knows an address Mealie can reach, so
    when it is unset those tests skip even under ``MEALIE_TEST_REQUIRED=1`` (CI does not set it
    yet; T022 wires it up and verifies the scrape tests against the pinned Mealie).
    """
    base = os.environ.get("MEALIE_TEST_FIXTURE_BASE_URL", "").rstrip("/")
    if not base:
        pytest.skip("MEALIE_TEST_FIXTURE_BASE_URL is not set")
    port = urlparse(base).port or 80
    server = ThreadingHTTPServer(("0.0.0.0", port), _QuietHandler)  # noqa: S104 - Mealie must reach it
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield base
    server.shutdown()
    server.server_close()


_COLLECTIONS = {
    "recipes": ("/api/recipes", "slug"),
    "foods": ("/api/foods", "id"),  # after the recipes that use them
    "units": ("/api/units", "id"),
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
