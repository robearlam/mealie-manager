"""Mealie connection settings: test and save (F01)."""

from dataclasses import dataclass, field

import httpx
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import (
    MealieClient,
    MealieError,
    MealieUnreachableError,
    check_version,
)
from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.messages import (
    ENTER_API_KEY,
    KEY_BAD_CHARACTERS,
    MEALIE_CONNECTED,
    MEALIE_SAVED_SUFFIX,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask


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


@dataclass(frozen=True, slots=True)
class _Checked:
    """A connection check: the result and the resolved key (None when the check failed)."""

    result: ConnectionResult
    key: str | None = field(repr=False)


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
        """The saved connection, or None when nothing is saved, the key cannot be read, or the
        key has a non-ASCII character that no request could carry (ADR-019)."""
        row = self._settings.get()
        if not row.mealie_base_url or row.mealie_api_key_enc is None:
            return None
        try:
            key = decrypt(self._secret_key, row.mealie_api_key_enc)
        except SecretUnreadableError:
            return None
        if not key.isascii():
            return None
        return MealieConnection(row.mealie_base_url, key)

    def test(self, base_url: str, api_key: str) -> ConnectionResult:
        """Check the connection without writing anything (F01)."""
        return self._check(base_url, api_key).result

    def save(self, base_url: str, api_key: str) -> ConnectionResult:
        """Test, and persist the connection only when the test succeeds (F01)."""
        checked = self._check(base_url, api_key)
        if not checked.result.ok or checked.key is None:
            return checked.result
        self._settings.set_mealie_connection(base_url, encrypt(self._secret_key, checked.key))
        self._session.commit()
        return ConnectionResult(True, checked.result.message + MEALIE_SAVED_SUFFIX, saved=True)

    def delete(self) -> None:
        """Forget the saved URL and key; plans and suggestions stay (C2)."""
        self._settings.clear_mealie_connection()
        self._session.commit()

    def _resolve_key(self, api_key: str) -> str:
        """The submitted or stored key, refused when it has a non-ASCII character (ADR-019)."""
        key = api_key or self._stored_key()
        if not key.isascii():
            raise _KeyProblemError(ConnectionResult(False, KEY_BAD_CHARACTERS))
        return key

    def _stored_key(self) -> str:
        """The stored key, for a field that was left blank."""
        stored = self._settings.get().mealie_api_key_enc
        if stored is None:
            raise _KeyProblemError(ConnectionResult(False, ENTER_API_KEY, key_missing=True))
        try:
            return decrypt(self._secret_key, stored)
        except SecretUnreadableError:
            raise _KeyProblemError(ConnectionResult(False, STORED_KEY_UNREADABLE)) from None

    def _check(self, base_url: str, api_key: str) -> "_Checked":
        try:
            key = self._resolve_key(api_key)
        except _KeyProblemError as problem:
            return _Checked(problem.result, None)
        try:
            with MealieClient(base_url, key, self._transport) as client:
                about = client.about()
                check_version(about)
                count = client.recipe_count()
        except MealieError as exc:
            return _Checked(ConnectionResult(False, exc.user_message), None)
        except (httpx.InvalidURL, httpx.RequestError):
            # A URL httpx cannot parse (bad IPv6 or port) or a reply it cannot decode.
            message = MealieUnreachableError(base_url).user_message
            return _Checked(ConnectionResult(False, message), None)
        noun = "recipe" if count == 1 else "recipes"
        message = MEALIE_CONNECTED.format(version=about.version, count=count, noun=noun)
        return _Checked(ConnectionResult(True, message), key)
