from fastapi import FastAPI
from sqlalchemy.orm import Session

from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.security import hash_password
from mealie_manager.services.auth import AuthService


def _session(app: FastAPI) -> Session:
    session: Session = app.state.session_factory()
    return session


def test_first_set_wins(app: FastAPI) -> None:
    with _session(app) as session:
        service = AuthService(session)
        assert service.is_configured() is False
        assert service.set_initial_password("first") is True
        assert service.set_initial_password("second") is False
        assert service.verify("first") is True
        assert service.verify("second") is False


def test_session_validity_and_version_bump(app: FastAPI) -> None:
    with _session(app) as session:
        service = AuthService(session)
        assert service.session_is_valid({"auth": True, "v": 1}) is False
        service.set_initial_password("pw")
        version = service.password_version()
        assert service.session_is_valid({"auth": True, "v": version}) is True
        assert service.session_is_valid({"auth": False, "v": version}) is False
        assert service.session_is_valid({}) is False
        SettingsRepository(session).replace_password_hash(hash_password("new"))
        session.commit()
        assert service.session_is_valid({"auth": True, "v": version}) is False
