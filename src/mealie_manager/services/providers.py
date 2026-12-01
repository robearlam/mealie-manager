"""The linked LLM provider: save, test, delete and the app-chosen model (F02, F20, F21)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import (
    LlmError,
    RecipeClassifier,
    RecipeUrlFinder,
    pick_model,
)
from mealie_manager.clients.llm.registry import PROVIDERS, provider_spec
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.repositories import LlmProviderRepository
from mealie_manager.messages import (
    ENTER_API_KEY,
    NONE_AVAILABLE,
    PROVIDER_ALREADY_LINKED,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask

type FinderFactory = Callable[[str, str, str | None], RecipeUrlFinder]  # (provider, key, model)
type ClassifierFactory = Callable[[str, str, str | None], RecipeClassifier]


class NoModelAvailableError(LlmError):
    """None of the preferred models is available to the key."""

    def __init__(self, display_name: str) -> None:
        super().__init__(NONE_AVAILABLE.format(name=display_name))


@dataclass(frozen=True, slots=True)
class ProviderView:
    """What the settings page shows for one provider; never carries the key itself."""

    name: str
    display_name: str
    chosen_model: str | None
    masked_key: str | None
    key_unreadable: bool
    linked: bool


@dataclass(frozen=True, slots=True)
class ProviderResult:
    ok: bool
    message: str
    key_missing: bool = False
    saved: bool = False
    model: str | None = None
    refused: bool = False


class ProviderService:
    """Own the ``llm_providers`` table and the encryption of its keys (F02).

    At most one provider is linked. The app picks its model from the preferred list.
    """

    def __init__(
        self,
        session: Session,
        secret_key: str,
        finder_factory: FinderFactory,
        preferred_models: Mapping[str, tuple[str, ...]],
        classifier_factory: ClassifierFactory | None = None,
    ) -> None:
        self._session = session
        self._secret_key = secret_key
        self._finder_factory = finder_factory
        self._classifier_factory = classifier_factory
        self._preferred = preferred_models
        self._providers = LlmProviderRepository(session)

    def _linked_row(self) -> LlmProvider | None:
        rows = [row for row in self._providers.all() if row.provider in PROVIDERS]
        return rows[0] if rows else None

    def linked_name(self) -> str | None:
        """The linked provider, or None when none is linked (F20)."""
        row = self._linked_row()
        return None if row is None else row.provider

    def linked_display_name(self) -> str | None:
        """The linked provider's display name, or None when none is linked (N2)."""
        name = self.linked_name()
        return None if name is None else provider_spec(name).display_name

    def views(self) -> list[ProviderView]:
        """One view per registered provider, in registry order (no network call)."""
        rows = {row.provider: row for row in self._providers.all()}
        return [self._view(spec.name, rows.get(spec.name)) for spec in PROVIDERS.values()]

    def _view(self, name: str, row: LlmProvider | None) -> ProviderView:
        masked: str | None = None
        unreadable = False
        if row is not None:
            try:
                masked = mask(decrypt(self._secret_key, row.api_key_enc))
            except SecretUnreadableError:
                unreadable = True
        return ProviderView(
            name=name,
            display_name=provider_spec(name).display_name,
            chosen_model=None if row is None else row.chosen_model,
            masked_key=masked,
            key_unreadable=unreadable,
            linked=row is not None,
        )

    def _resolve_key(self, provider: str, api_key: str) -> str | ProviderResult:
        """The key to use (typed, else stored) or the failure result."""
        key = api_key.strip()
        if key:
            return key
        row = self._providers.get(provider)
        if row is None:
            return ProviderResult(False, ENTER_API_KEY, key_missing=True)
        try:
            return decrypt(self._secret_key, row.api_key_enc)
        except SecretUnreadableError:
            return ProviderResult(False, STORED_KEY_UNREADABLE)

    def _pick(self, provider: str, key: str) -> str:
        """List the key's models and pick the first preferred one; may raise ``LlmError``."""
        available = self._finder_factory(provider, key, None).list_models()
        picked = pick_model(self._preferred.get(provider, ()), available)
        if picked is None:
            raise NoModelAvailableError(provider_spec(provider).display_name)
        return picked

    def test(self, provider: str, api_key: str) -> ProviderResult:
        """Check a key and show the model that would be used; write nothing (F02, F21)."""
        provider_spec(provider)
        key = self._resolve_key(provider, api_key)
        if isinstance(key, ProviderResult):
            return key
        try:
            model = self._pick(provider, key)
        except LlmError as exc:
            return ProviderResult(False, exc.user_message)
        return ProviderResult(True, PROVIDER_VALID, model=model)

    def save(self, provider: str, api_key: str) -> ProviderResult:
        """Check the key, pick the model and store both; a blank key keeps the stored one (F20)."""
        spec = provider_spec(provider)
        other = self._linked_row()
        if other is not None and other.provider != provider:
            name = provider_spec(other.provider).display_name
            return ProviderResult(False, PROVIDER_ALREADY_LINKED.format(name=name), refused=True)
        key = self._resolve_key(provider, api_key)
        if isinstance(key, ProviderResult):
            return key
        try:
            model = self._pick(provider, key)
        except LlmError as exc:
            return ProviderResult(False, exc.user_message)
        stored = self._providers.get(spec.name)
        if api_key.strip() or stored is None:
            encrypted = encrypt(self._secret_key, key)
        else:
            encrypted = stored.api_key_enc  # a blank key keeps the stored one
        self._providers.upsert(spec.name, encrypted, model)
        self._session.commit()
        return ProviderResult(True, PROVIDER_SAVED, saved=True, model=model)

    def delete(self, provider: str) -> None:
        """Unlink a provider; one that is not linked changes nothing (F20)."""
        provider_spec(provider)
        self._providers.delete(provider)
        self._session.commit()

    def _resolve(self) -> tuple[str, str, str] | None:
        """(provider, key, model) of the linked provider, or None when there is none to use.

        A row without a chosen model picks and stores one first; that may raise ``LlmError``.
        """
        row = self._linked_row()
        if row is None:
            return None
        try:
            key = decrypt(self._secret_key, row.api_key_enc)
        except SecretUnreadableError:
            return None
        model = row.chosen_model
        if model is None:
            model = self._pick(row.provider, key)
            self._providers.upsert(row.provider, row.api_key_enc, model)
            self._session.commit()
        return row.provider, key, model

    def finder(self) -> RecipeUrlFinder | None:
        """A finder for the linked provider, or None when there is none to use (F02).

        A row without a chosen model picks and stores one first; that may raise ``LlmError``.
        """
        resolved = self._resolve()
        return None if resolved is None else self._finder_factory(*resolved)

    def classifier(self) -> RecipeClassifier | None:
        """A classifier for the linked provider, or None when there is none to use (N2).

        Like ``finder``, this may pick the model first and raise ``LlmError``.
        """
        if self._classifier_factory is None:
            return None
        resolved = self._resolve()
        return None if resolved is None else self._classifier_factory(*resolved)
