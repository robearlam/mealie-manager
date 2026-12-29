import socket
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
import uvicorn
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update

from mealie_manager.clock import FixedClock
from mealie_manager.config import Settings
from mealie_manager.db.models import AppSettings, RecipeCache
from mealie_manager.main import Overrides, create_app
from tests.acceptance.helpers import set_password
from tests.fakes.fake_llm import FakeClassifier, FakeDescriber, FakeUrlFinder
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
def fake_classifier(fake_finder: FakeUrlFinder) -> FakeClassifier:
    return FakeClassifier(finder=fake_finder)


@pytest.fixture
def fake_describer() -> FakeDescriber:
    return FakeDescriber()


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(date(2026, 11, 30))


@pytest.fixture
def app(
    tmp_path: Path,
    secret_key: str,
    clock: FixedClock,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    fake_classifier: FakeClassifier,
    fake_describer: FakeDescriber,
) -> FastAPI:
    settings = Settings(secret_key=secret_key, data_dir=tmp_path / "data")

    def finder_factory(provider: str, api_key: str, model: str | None) -> FakeUrlFinder:
        fake_finder.provider = provider
        fake_finder.api_key = api_key
        fake_finder.model = model
        return fake_finder

    def classifier_factory(provider: str, api_key: str, model: str | None) -> FakeClassifier:
        fake_classifier.provider = provider
        fake_classifier.api_key = api_key
        fake_classifier.model = model
        return fake_classifier

    def describer_factory(provider: str, api_key: str, model: str | None) -> FakeDescriber:
        fake_describer.provider = provider
        fake_describer.api_key = api_key
        fake_describer.model = model
        return fake_describer

    overrides = Overrides(
        clock=clock,
        mealie_transport=fake_mealie.transport,
        finder_factory=finder_factory,
        classifier_factory=classifier_factory,
        describer_factory=describer_factory,
    )
    return create_app(settings, overrides)


@dataclass(frozen=True)
class LiveServer:
    url: str


@pytest.fixture
def live_server(app: FastAPI) -> Iterator[LiveServer]:
    """Serve ``app`` (wired to the fakes) on a free localhost port for browser tests."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 5
        while not server.started and time.monotonic() < deadline:
            time.sleep(0.02)
        assert server.started, "live server did not start within 5 s"
        yield LiveServer(url=f"http://127.0.0.1:{port}")
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        sock.close()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


@pytest.fixture
def reset_tags_reread(app: FastAPI) -> Callable[[], None]:
    """Put the app in the state the previous release left: flag false, saved copies untagged."""

    def reset() -> None:
        with app.state.session_factory() as session:
            session.execute(update(AppSettings).values(tags_reread_done=False))
            session.execute(update(RecipeCache).values(tags=[]))
            session.commit()

    return reset


@pytest.fixture
def reset_nutrition_reread(app: FastAPI) -> Callable[[], None]:
    """Put the app as the previous release left it: flag false, saved copies without levels."""

    def reset() -> None:
        with app.state.session_factory() as session:
            session.execute(update(AppSettings).values(nutrition_reread_done=False))
            session.execute(update(RecipeCache).values(calorie_level=None, protein_level=None))
            session.commit()

    return reset


@pytest.fixture
def authed_client(app: FastAPI) -> TestClient:
    """A client with the admin password set and logged in; Mealie not connected."""
    test_client = TestClient(app)
    set_password(test_client)
    return test_client


@pytest.fixture
def logged_in_client(authed_client: TestClient, fake_mealie: FakeMealie) -> TestClient:
    """``authed_client`` plus the Mealie connection saved against ``fake_mealie``."""
    response = authed_client.post(
        "/settings/mealie",
        data={"base_url": fake_mealie.base_url, "api_key": fake_mealie.api_key},
    )
    assert response.status_code == 200
    return authed_client
