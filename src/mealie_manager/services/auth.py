"""Admin password and session validity (F11)."""

from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.security import hash_password, verify_password


class AuthService:
    """Single admin password: first-run setup, verification and session checks."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._settings = SettingsRepository(session)

    def is_configured(self) -> bool:
        return self._settings.get().admin_password_hash is not None

    def password_version(self) -> int:
        return self._settings.get().password_version

    def set_initial_password(self, password: str) -> bool:
        """Store the first password; False if one already exists (F11)."""
        changed = self._settings.set_initial_password_hash(hash_password(password))
        self._session.commit()
        return changed

    def verify(self, password: str) -> bool:
        """Check a password against the stored hash (F11)."""
        stored = self._settings.get().admin_password_hash
        return stored is not None and verify_password(stored, password)

    def session_is_valid(self, session_data: Mapping[str, Any]) -> bool:
        """A session is valid when it is authenticated for the current password version."""
        if session_data.get("auth") is not True:
            return False
        stored = self._settings.get()
        return stored.admin_password_hash is not None and (
            session_data.get("v") == stored.password_version
        )
