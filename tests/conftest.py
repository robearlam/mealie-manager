from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mealie_manager.clock import FixedClock
from mealie_manager.config import Settings
from mealie_manager.main import Overrides, create_app
from tests.acceptance.helpers import set_password
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

TEST_SECRET_KEY = "test-secret-key-0123456789-abcdefghijklmnop"


@pytest.fixture(autouse=True)
def secret_key(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("MEALIE_MANAGER_SECRET_KEY", TEST_SECRET_KEY)
    return TEST_SECRET_KEY


@pytest.fixture
def fake_mealie() -> FakeMealie:
    return FakeMealie()


@pytest.fixture
def fake_finder() -> FakeUrlFinder:
    return FakeUrlFinder()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(date(2026, 11, 30))


@pytest.fixture
def app(tmp_path: Path, secret_key: str, clock: FixedClock, fake_mealie: FakeMealie) -> FastAPI:
    settings = Settings(secret_key=secret_key, data_dir=tmp_path / "data")
    return create_app(settings, Overrides(clock=clock, mealie_transport=fake_mealie.transport))


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def authed_client(app: FastAPI) -> TestClient:
    """A client with the admin password set and logged in; Mealie not connected."""
    test_client = TestClient(app)
    set_password(test_client)
    return test_client
