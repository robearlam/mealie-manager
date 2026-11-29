"""Repositories: the only place that builds SQLAlchemy queries."""

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from mealie_manager.db.models import AppSettings

SETTINGS_ID = 1


class SettingsRepository:
    """Access to the single ``app_settings`` row."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> AppSettings:
        row = self._session.scalars(select(AppSettings).where(AppSettings.id == SETTINGS_ID)).one()
        self._session.refresh(row)
        return row

    def set_initial_password_hash(self, password_hash: str) -> bool:
        """Store the hash only if none exists yet; return whether a row changed."""
        result = self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID, AppSettings.admin_password_hash.is_(None))
            .values(admin_password_hash=password_hash)
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]  # CursorResult has rowcount

    def set_mealie_connection(self, base_url: str, api_key_enc: str) -> None:
        """Store the Mealie base URL and the encrypted API key."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(mealie_base_url=base_url, mealie_api_key_enc=api_key_enc)
        )

    def replace_password_hash(self, password_hash: str) -> None:
        """Set a new hash and bump the version so older sessions stop working."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(
                admin_password_hash=password_hash,
                password_version=AppSettings.password_version + 1,
            )
        )
