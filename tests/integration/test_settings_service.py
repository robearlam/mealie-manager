from fastapi import FastAPI
from sqlalchemy.orm import Session

from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.security import decrypt
from mealie_manager.services.settings import (
    MealieSettingsService,
    PlanningSettingsService,
    PlanningSettingsView,
)
from tests.fakes.fake_mealie import FakeMealie


def _session(app: FastAPI) -> Session:
    session: Session = app.state.session_factory()
    return session


def _service(app: FastAPI, session: Session, secret: str) -> MealieSettingsService:
    return MealieSettingsService(session, secret, app.state.mealie_transport)


def test_save_stores_url_and_encrypted_key(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        result = _service(app, session, secret_key).save(fake_mealie.base_url, fake_mealie.api_key)
        row = SettingsRepository(session).get()
        assert result.ok
        assert result.saved
        assert result.message == "Connected — Mealie v2.8.0, 0 recipes. Saved."
        assert row.mealie_base_url == fake_mealie.base_url
        assert row.mealie_api_key_enc is not None
        assert fake_mealie.api_key not in row.mealie_api_key_enc
        assert decrypt(secret_key, row.mealie_api_key_enc) == fake_mealie.api_key


def test_failed_save_leaves_fresh_database_null(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        service = _service(app, session, secret_key)
        assert service.save(fake_mealie.base_url, "wrong").message == (
            "Mealie rejected the API key (401)"
        )
        assert service.save("https://nowhere.example.org", "k").message == (
            "Could not reach Mealie at https://nowhere.example.org"
        )
        row = SettingsRepository(session).get()
        assert row.mealie_base_url is None
        assert row.mealie_api_key_enc is None


def test_failed_save_keeps_previous_connection(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        service = _service(app, session, secret_key)
        service.save(fake_mealie.base_url, fake_mealie.api_key)
        before = SettingsRepository(session).get().mealie_api_key_enc
        fake_mealie.version = "v1.12.0"
        result = service.save("https://mealie.example.com/", fake_mealie.api_key)
        assert result.message == "Mealie v2 or later is required (found v1.12.0)"
        row = SettingsRepository(session).get()
        assert (row.mealie_base_url, row.mealie_api_key_enc) == (fake_mealie.base_url, before)


def test_test_never_writes(app: FastAPI, fake_mealie: FakeMealie, secret_key: str) -> None:
    with _session(app) as session:
        result = _service(app, session, secret_key).test(fake_mealie.base_url, fake_mealie.api_key)
        assert result.ok
        assert not result.saved
        assert SettingsRepository(session).get().mealie_api_key_enc is None


def test_blank_key_reuses_stored_key(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        service = _service(app, session, secret_key)
        service.save(fake_mealie.base_url, fake_mealie.api_key)
        fake_mealie.requests.clear()
        assert service.test(fake_mealie.base_url, "").ok
        header = fake_mealie.requests[0].headers["Authorization"]
        assert header == f"Bearer {fake_mealie.api_key}"


def test_blank_key_with_nothing_saved_makes_no_request(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        result = _service(app, session, secret_key).save(fake_mealie.base_url, "")
        assert result.key_missing
        assert result.message == "Enter the API key"
        assert fake_mealie.requests == []


def test_unreadable_stored_key(app: FastAPI, fake_mealie: FakeMealie, secret_key: str) -> None:
    with _session(app) as session:
        _service(app, session, secret_key).save(fake_mealie.base_url, fake_mealie.api_key)
        other = _service(app, session, secret_key + "-changed")
        assert other.view().key_unreadable
        result = other.test(fake_mealie.base_url, "")
        assert result.message == "Stored key can't be read (secret key changed) — enter it again"
        assert other.save(fake_mealie.base_url, fake_mealie.api_key).saved


def test_connection_is_none_until_saved_and_when_key_unreadable(
    app: FastAPI, fake_mealie: FakeMealie, secret_key: str
) -> None:
    with _session(app) as session:
        service = _service(app, session, secret_key)
        assert service.connection() is None
        service.save(fake_mealie.base_url, fake_mealie.api_key)
        connection = service.connection()
        assert connection is not None
        assert (connection.base_url, connection.api_key) == (
            fake_mealie.base_url,
            fake_mealie.api_key,
        )
        assert fake_mealie.api_key not in repr(connection)
        assert _service(app, session, secret_key + "-changed").connection() is None


def test_planning_defaults_then_save_and_read_back(app: FastAPI) -> None:
    with _session(app) as session:
        service = PlanningSettingsService(session)
        defaults = service.view()
        assert (defaults.no_repeat_days, defaults.suggestion_count) == (14, 3)
        assert "salt" in defaults.staples
        service.save(21, 5, ("rice", "olive oil"))
    with _session(app) as session:
        assert PlanningSettingsService(session).view() == PlanningSettingsView(
            21, 5, ("rice", "olive oil")
        )


def test_view_masks_key(app: FastAPI, fake_mealie: FakeMealie, secret_key: str) -> None:
    with _session(app) as session:
        service = _service(app, session, secret_key)
        assert service.view().masked_key is None
        service.save(fake_mealie.base_url, fake_mealie.api_key)
        view = service.view()
        assert view.masked_key == "••••-key"
        assert view.base_url == fake_mealie.base_url
