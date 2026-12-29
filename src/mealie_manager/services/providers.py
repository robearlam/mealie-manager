"""The linked LLM provider: check key, link with a chosen model, delete (F02, F20, ADR-014)."""

from collections.abc import Callable
from dataclasses import dataclass, replace

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import (
    LlmError,
    PlanDescriber,
    RecipeClassifier,
    RecipeUrlFinder,
)
from mealie_manager.clients.llm.registry import PROVIDERS, provider_spec
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.repositories import LlmProviderRepository
from mealie_manager.domain.modelchoice import ModelChoices, choices
from mealie_manager.messages import (
    ENTER_API_KEY,
    KEY_BAD_CHARACTERS,
    NO_CHAT_MODELS,
    PROVIDER_ALREADY_LINKED,
    PROVIDER_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask

type FinderFactory = Callable[[str, str, str | None], RecipeUrlFinder]  # (provider, key, model)
type ClassifierFactory = Callable[[str, str, str | None], RecipeClassifier]
type DescriberFactory = Callable[[str, str, str | None], PlanDescriber]


class NoChatModelsError(LlmError):
    """The key lists no model that can chat."""

    def __init__(self, display_name: str) -> None:
        super().__init__(NO_CHAT_MODELS.format(name=display_name))


class ApiKeyMissingError(LlmError):
    """No key was typed and none is stored."""

    def __init__(self) -> None:
        super().__init__(ENTER_API_KEY)


class StoredKeyUnreadableError(LlmError):
    """The stored key cannot be decrypted (the secret key changed)."""

    def __init__(self) -> None:
        super().__init__(STORED_KEY_UNREADABLE)


class KeyCharactersError(LlmError):
    """The key has a non-ASCII character, so no request can carry it (ADR-019)."""

    def __init__(self) -> None:
        super().__init__(KEY_BAD_CHARACTERS)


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
    model_invalid: bool = False
    choices: ModelChoices | None = None


class ProviderService:
    """Own the ``llm_providers`` table and the encryption of its keys (F02).

    At most one provider is linked. The user chooses its model from the key's own list; a
    provider with no model has AI off (ADR-014).
    """

    def __init__(
        self,
        session: Session,
        secret_key: str,
        finder_factory: FinderFactory,
        classifier_factory: ClassifierFactory | None = None,
        describer_factory: DescriberFactory | None = None,
    ) -> None:
        self._session = session
        self._secret_key = secret_key
        self._finder_factory = finder_factory
        self._classifier_factory = classifier_factory
        self._describer_factory = describer_factory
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

    def active_name(self) -> str | None:
        """The linked provider when it has a chosen model, else None: AI is off (ADR-014)."""
        row = self._linked_row()
        return row.provider if row is not None and row.chosen_model else None

    def active_model(self) -> str | None:
        """The linked provider's chosen model, or None; the key is not read."""
        row = self._linked_row()
        return None if row is None else row.chosen_model

    def active_display_name(self) -> str | None:
        """Display name of the provider AI uses, or None when AI is off."""
        name = self.active_name()
        return None if name is None else provider_spec(name).display_name

    def model_missing_display_name(self) -> str | None:
        """Display name of a linked provider that has no model chosen, else None."""
        row = self._linked_row()
        if row is None or row.chosen_model:
            return None
        return provider_spec(row.provider).display_name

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

    def _resolve_key(self, provider: str, api_key: str) -> str:
        """The key to use (typed, else stored); raises ``LlmError`` when there is none or it has
        a non-ASCII character."""
        key = api_key.strip() or self._stored_key(provider)
        if not key.isascii():
            raise KeyCharactersError
        return key

    def _stored_key(self, provider: str) -> str:
        row = self._providers.get(provider)
        if row is None:
            raise ApiKeyMissingError
        try:
            return decrypt(self._secret_key, row.api_key_enc)
        except SecretUnreadableError as exc:
            raise StoredKeyUnreadableError from exc

    def check_key(self, provider: str, api_key: str) -> ModelChoices:
        """Check a key and return the models it can chat with; write nothing (F02, ADR-014).

        Raises ``LlmError`` (``ApiKeyMissingError``, ``LlmAuthError``, ``NoChatModelsError``...).
        """
        spec = provider_spec(provider)
        key = self._resolve_key(provider, api_key)
        models = self._finder_factory(provider, key, None).list_models()
        found = choices(provider, models)
        if found is None:
            raise NoChatModelsError(spec.display_name)
        return found

    def choices_for_stored(self, provider: str) -> ModelChoices:
        """The stored key's model list with the stored model selected when still listed (C2).

        Raises ``LlmError`` (``ApiKeyMissingError``, ``StoredKeyUnreadableError``,
        ``LlmAuthError``, ``NoChatModelsError``...). Writes nothing.
        """
        found = self.check_key(provider, "")
        row = self._providers.get(provider)
        stored = None if row is None else row.chosen_model
        if stored and stored in {item.id for item in found.models}:
            return replace(found, selected=stored)
        return found

    def change_model(self, provider: str, model: str) -> ProviderResult:
        """Store a new model for the linked provider, leaving its key untouched (C2, ADR-014)."""
        provider_spec(provider)
        if self._providers.get(provider) is None:
            return ProviderResult(False, ApiKeyMissingError().user_message, key_missing=True)
        try:
            found = self.check_key(provider, "")
        except LlmError as exc:
            return ProviderResult(False, exc.user_message)
        chosen = model.strip()
        if not chosen or chosen not in {item.id for item in found.models}:
            return ProviderResult(False, "", model_invalid=True, choices=found)
        self._providers.set_model(provider, chosen)
        self._session.commit()
        return ProviderResult(True, PROVIDER_SAVED, saved=True, model=chosen)

    def link(self, provider: str, api_key: str, model: str | None) -> ProviderResult:
        """Check the key, then store it with the chosen model (or none); a blank key keeps the
        stored one. A rejected key stores nothing (F20, ADR-014)."""
        spec = provider_spec(provider)
        other = self._linked_row()
        if other is not None and other.provider != provider:
            name = provider_spec(other.provider).display_name
            return ProviderResult(False, PROVIDER_ALREADY_LINKED.format(name=name), refused=True)
        try:
            found = self.check_key(provider, api_key)
        except ApiKeyMissingError as exc:
            return ProviderResult(False, exc.user_message, key_missing=True)
        except LlmError as exc:
            return ProviderResult(False, exc.user_message)
        chosen = (model or "").strip() or None
        if chosen is not None and chosen not in {item.id for item in found.models}:
            return ProviderResult(False, "", model_invalid=True, choices=found)
        stored = self._providers.get(spec.name)
        if api_key.strip() or stored is None:
            encrypted = encrypt(self._secret_key, self._resolve_key(provider, api_key))
        else:
            encrypted = stored.api_key_enc  # a blank key keeps the stored one
        self._providers.upsert(spec.name, encrypted, chosen)
        self._session.commit()
        return ProviderResult(True, PROVIDER_SAVED, saved=True, model=chosen, choices=found)

    def delete(self, provider: str) -> None:
        """Unlink a provider; one that is not linked changes nothing (F20)."""
        provider_spec(provider)
        self._providers.delete(provider)
        self._session.commit()

    def _resolve(self) -> tuple[str, str, str] | None:
        """(provider, key, model) of the linked provider, or None when there is none to use:
        no provider, an unreadable or non-ASCII key, or no model chosen (AI off)."""
        row = self._linked_row()
        if row is None or not row.chosen_model:
            return None
        try:
            key = decrypt(self._secret_key, row.api_key_enc)
        except SecretUnreadableError:
            return None
        if not key.isascii():
            return None
        return row.provider, key, row.chosen_model

    def finder(self) -> RecipeUrlFinder | None:
        """A finder for the linked provider, or None when there is none to use (F02)."""
        resolved = self._resolve()
        return None if resolved is None else self._finder_factory(*resolved)

    def classifier(self) -> RecipeClassifier | None:
        """A classifier for the linked provider, or None when there is none to use (N2)."""
        if self._classifier_factory is None:
            return None
        resolved = self._resolve()
        return None if resolved is None else self._classifier_factory(*resolved)

    def describer(self) -> PlanDescriber | None:
        """A describer for the linked provider, or None when there is none to use (F81)."""
        if self._describer_factory is None:
            return None
        resolved = self._resolve()
        return None if resolved is None else self._describer_factory(*resolved)
