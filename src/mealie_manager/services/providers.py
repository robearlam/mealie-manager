"""LLM provider accounts: save, test, delete and choose the active one (F02)."""

from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmError, RecipeUrlFinder
from mealie_manager.clients.llm.registry import PROVIDERS, provider_spec
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.repositories import LlmProviderRepository, SettingsRepository
from mealie_manager.messages import (
    ENTER_API_KEY,
    LINK_PROVIDER_FIRST,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask

type FinderFactory = Callable[[str, str, str], RecipeUrlFinder]  # (provider, api_key, model)


@dataclass(frozen=True, slots=True)
class ProviderView:
    """What the settings page shows for one provider; never carries the key itself."""

    name: str
    display_name: str
    default_model: str
    model: str  # the stored model, or the default when none is stored
    masked_key: str | None
    key_unreadable: bool
    linked: bool
    active: bool


@dataclass(frozen=True, slots=True)
class ProviderResult:
    ok: bool
    message: str
    key_missing: bool = False
    saved: bool = False


class ProviderService:
    """Own the ``llm_providers`` table and the encryption of its keys (F02)."""

    def __init__(self, session: Session, secret_key: str, finder_factory: FinderFactory) -> None:
        self._session = session
        self._secret_key = secret_key
        self._finder_factory = finder_factory
        self._providers = LlmProviderRepository(session)
        self._settings = SettingsRepository(session)

    def active_name(self) -> str | None:
        """The active provider, or None when none is set or its row is gone."""
        name = self._settings.get().active_provider
        if name is None or self._providers.get(name) is None:
            return None
        return name

    def views(self) -> list[ProviderView]:
        """One view per registered provider, in registry order (no network call)."""
        active = self.active_name()
        rows = {row.provider: row for row in self._providers.all()}
        return [self._view(spec.name, rows.get(spec.name), active) for spec in PROVIDERS.values()]

    def _view(self, name: str, row: LlmProvider | None, active: str | None) -> ProviderView:
        spec = provider_spec(name)
        masked: str | None = None
        unreadable = False
        if row is not None:
            try:
                masked = mask(decrypt(self._secret_key, row.api_key_enc))
            except SecretUnreadableError:
                unreadable = True
        model = row.model if row is not None and row.model else spec.default_model
        return ProviderView(
            name=name,
            display_name=spec.display_name,
            default_model=spec.default_model,
            model=model,
            masked_key=masked,
            key_unreadable=unreadable,
            linked=row is not None,
            active=active == name,
        )

    def save(self, provider: str, api_key: str, model: str) -> ProviderResult:
        """Store the key and model without checking them; a blank key keeps the stored one (F02)."""
        spec = provider_spec(provider)
        key = api_key.strip()
        existing = self._providers.get(provider)
        if key:
            encrypted = encrypt(self._secret_key, key)
        elif existing is not None:
            encrypted = existing.api_key_enc
        else:
            return ProviderResult(False, ENTER_API_KEY, key_missing=True)
        chosen = model.strip()
        stored_model = None if not chosen or chosen == spec.default_model else chosen
        self._providers.upsert(provider, encrypted, stored_model)
        self._session.commit()
        return ProviderResult(True, PROVIDER_SAVED, saved=True)

    def test(self, provider: str, api_key: str, model: str) -> ProviderResult:
        """Check a key with one ``check_key`` call and write nothing (F02)."""
        spec = provider_spec(provider)
        key = api_key.strip()
        if not key:
            row = self._providers.get(provider)
            if row is None:
                return ProviderResult(False, ENTER_API_KEY, key_missing=True)
            try:
                key = decrypt(self._secret_key, row.api_key_enc)
            except SecretUnreadableError:
                return ProviderResult(False, STORED_KEY_UNREADABLE)
        chosen = model.strip() or spec.default_model
        try:
            self._finder_factory(provider, key, chosen).check_key()
        except LlmError as exc:
            return ProviderResult(False, exc.user_message)
        return ProviderResult(True, PROVIDER_VALID)

    def delete(self, provider: str) -> None:
        """Remove a provider; clears the active provider when it was this one (F02)."""
        provider_spec(provider)
        self._providers.delete(provider)
        if self._settings.get().active_provider == provider:
            self._settings.set_active_provider(None)
        self._session.commit()

    def set_active(self, provider: str) -> ProviderResult:
        """Make a linked provider the active one (F02)."""
        spec = provider_spec(provider)
        if self._providers.get(provider) is None:
            return ProviderResult(False, LINK_PROVIDER_FIRST.format(name=spec.display_name))
        self._settings.set_active_provider(provider)
        self._session.commit()
        return ProviderResult(True, "", saved=True)

    def active_finder(self) -> RecipeUrlFinder | None:
        """A finder for the active provider, or None when there is none to use (F02)."""
        name = self._settings.get().active_provider
        if name is None or name not in PROVIDERS:
            return None
        row = self._providers.get(name)
        if row is None:
            return None
        try:
            key = decrypt(self._secret_key, row.api_key_enc)
        except SecretUnreadableError:
            return None
        return self._finder_factory(name, key, row.model or PROVIDERS[name].default_model)
