"""Mealie connection settings: test and save (F01)."""

from dataclasses import dataclass, field

import httpx
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient, MealieError, check_version
from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask
from mealie_manager.web.messages import (
    ENTER_API_KEY,
    MEALIE_CONNECTED,
    MEALIE_SAVED_SUFFIX,
    STORED_KEY_UNREADABLE,
)


@dataclass(frozen=True, slots=True)
class MealieSettingsView:
    """What the settings page shows; never carries the key itself."""

    base_url: str
    masked_key: str | None
    key_unreadable: bool


@dataclass(frozen=True, slots=True)
class ConnectionResult:
    ok: bool
    message: str
    saved: bool = False
    key_missing: bool = False


@dataclass(frozen=True, slots=True)
class MealieConnection:
    """A saved connection with its key decrypted; never render or log it."""

    base_url: str
    api_key: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class PlanningSettingsView:
    no_repeat_days: int
    suggestion_count: int
    staples: tuple[str, ...]


class PlanningSettingsService:
    """Read and save the planning settings (F12)."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._settings = SettingsRepository(session)

    def view(self) -> PlanningSettingsView:
        row = self._settings.get()
        return PlanningSettingsView(row.no_repeat_days, row.suggestion_count, tuple(row.staples))

    def save(self, no_repeat_days: int, suggestion_count: int, staples: tuple[str, ...]) -> None:
        """Store the validated planning settings (F12)."""
        self._settings.set_planning(no_repeat_days, suggestion_count, staples)
        self._session.commit()


class _KeyProblemError(Exception):
    def __init__(self, result: ConnectionResult) -> None:
        super().__init__(result.message)
        self.result = result


class MealieSettingsService:
    """Test a Mealie connection and save it only when the test succeeds (F01)."""

    def __init__(
        self,
        session: Session,
        secret_key: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._session = session
        self._secret_key = secret_key
        self._transport = transport
        self._settings = SettingsRepository(session)

    def view(self) -> MealieSettingsView:
        """Return the saved URL and masked key (no network call)."""
        row = self._settings.get()
        masked: str | None = None
        unreadable = False
        if row.mealie_api_key_enc is not None:
            try:
                masked = mask(decrypt(self._secret_key, row.mealie_api_key_enc))
            except SecretUnreadableError:
                unreadable = True
        return MealieSettingsView(row.mealie_base_url or "", masked, unreadable)

    def connection(self) -> MealieConnection | None:
        """The saved connection, or None when nothing is saved or the key cannot be read."""
        row = self._settings.get()
        if not row.mealie_base_url or row.mealie_api_key_enc is None:
            return None
        try:
            key = decrypt(self._secret_key, row.mealie_api_key_enc)
        except SecretUnreadableError:
            return None
        return MealieConnection(row.mealie_base_url, key)

    def test(self, base_url: str, api_key: str) -> ConnectionResult:
        """Check the connection without writing anything (F01)."""
        return self._check(base_url, api_key)

    def save(self, base_url: str, api_key: str) -> ConnectionResult:
        """Test, and persist the connection only when the test succeeds (F01)."""
        result = self._check(base_url, api_key)
        if not result.ok:
            return result
        key = self._resolve_key(api_key)
        self._settings.set_mealie_connection(base_url, encrypt(self._secret_key, key))
        self._session.commit()
        return ConnectionResult(True, result.message + MEALIE_SAVED_SUFFIX, saved=True)

    def _resolve_key(self, api_key: str) -> str:
        """Use the submitted key, or the stored one when the field was left blank."""
        if api_key:
            return api_key
        stored = self._settings.get().mealie_api_key_enc
        if stored is None:
            raise _KeyProblemError(ConnectionResult(False, ENTER_API_KEY, key_missing=True))
        try:
            return decrypt(self._secret_key, stored)
        except SecretUnreadableError:
            raise _KeyProblemError(ConnectionResult(False, STORED_KEY_UNREADABLE)) from None

    def _check(self, base_url: str, api_key: str) -> ConnectionResult:
        try:
            key = self._resolve_key(api_key)
        except _KeyProblemError as problem:
            return problem.result
        try:
            with MealieClient(base_url, key, self._transport) as client:
                about = client.about()
                check_version(about)
                count = client.recipe_count()
        except MealieError as exc:
            return ConnectionResult(False, exc.user_message)
        noun = "recipe" if count == 1 else "recipes"
        message = MEALIE_CONNECTED.format(version=about.version, count=count, noun=noun)
        return ConnectionResult(True, message)
