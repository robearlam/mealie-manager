from collections.abc import Iterator
from pathlib import Path
from typing import NoReturn

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmAuthError, LlmUnavailableError
from mealie_manager.clients.llm.registry import PROVIDERS, UnknownProviderError
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.domain.models import ModelInfo
from mealie_manager.messages import (
    ENTER_API_KEY,
    KEY_BAD_CHARACTERS,
    PROVIDER_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import decrypt, encrypt
from mealie_manager.services.providers import (
    ApiKeyMissingError,
    KeyCharactersError,
    NoChatModelsError,
    ProviderService,
    StoredKeyUnreadableError,
)
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder

NO_CHAT_MODELS = "This {name} key can't use any chat models"


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    path = tmp_path / "t.db"
    run_migrations(path)
    with make_session_factory(make_engine(path))() as db:
        yield db


@pytest.fixture
def finder() -> FakeUrlFinder:
    return FakeUrlFinder()


@pytest.fixture
def factory_calls() -> list[tuple[str, str, str | None]]:
    return []


@pytest.fixture
def service(
    session: Session, finder: FakeUrlFinder, factory_calls: list[tuple[str, str, str | None]]
) -> ProviderService:
    def factory(provider: str, api_key: str, model: str | None) -> FakeUrlFinder:
        factory_calls.append((provider, api_key, model))
        finder.provider, finder.api_key, finder.model = provider, api_key, model
        return finder

    return ProviderService(session, TEST_SECRET_KEY, factory)


def _row(session: Session, name: str) -> LlmProvider | None:
    session.expire_all()
    return session.get(LlmProvider, name)


def _models(session: Session) -> dict[str, str | None]:
    session.expire_all()
    return {row.provider: row.chosen_model for row in session.scalars(select(LlmProvider)).all()}


def _count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(LlmProvider)) or 0


def test_views_list_every_provider_unlinked(service: ProviderService) -> None:
    views = service.views()
    assert [view.name for view in views] == list(PROVIDERS)
    assert not any(view.linked for view in views)
    assert [view.chosen_model for view in views] == [None, None, None]
    assert service.linked_name() is None
    assert service.active_name() is None


def test_check_key_returns_the_choices_and_writes_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    finder.models = [ModelInfo("a", 1, True), ModelInfo("b", 2, True)]
    found = service.check_key("anthropic", "sk-typed")
    assert [model.id for model in found.models] == ["b", "a"]
    assert found.selected == "b"
    assert found.recommended is None
    assert finder.key_checks == ["sk-typed"]
    assert _count(session) == 0


def test_check_key_lists_models_with_no_model_given(
    service: ProviderService, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    service.check_key("openai", "k")
    assert factory_calls == [("openai", "k", None)]


def test_check_key_with_blank_key_uses_the_stored_key(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    service.link("anthropic", "sk-stored", None)
    finder.key_checks.clear()
    service.check_key("anthropic", "")
    assert finder.key_checks == ["sk-stored"]


def test_check_key_with_blank_key_and_nothing_stored(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    with pytest.raises(ApiKeyMissingError) as info:
        service.check_key("anthropic", "")
    assert info.value.user_message == ENTER_API_KEY
    assert finder.key_checks == []


def test_check_key_with_unreadable_stored_key(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    session.add(
        LlmProvider(provider="anthropic", api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"))
    )
    session.commit()
    with pytest.raises(StoredKeyUnreadableError) as info:
        service.check_key("anthropic", "")
    assert info.value.user_message == STORED_KEY_UNREADABLE
    assert finder.key_checks == []


BAD_KEY = "sk-abc" + chr(0x201D) + "def"


def _store_bad_key(session: Session) -> str:
    encrypted = encrypt(TEST_SECRET_KEY, BAD_KEY)
    session.add(LlmProvider(provider="openai", api_key_enc=encrypted, chosen_model="o1"))
    session.commit()
    return encrypted


@pytest.mark.parametrize("typed", [BAD_KEY, ""])
def test_check_key_refuses_a_non_ascii_key_before_building_an_adapter(
    service: ProviderService,
    session: Session,
    typed: str,
    factory_calls: list[tuple[str, str, str | None]],
) -> None:
    if not typed:
        _store_bad_key(session)
    with pytest.raises(KeyCharactersError) as info:
        service.check_key("openai", typed)
    assert info.value.user_message == KEY_BAD_CHARACTERS
    assert factory_calls == []


def test_link_with_a_typed_non_ascii_key_writes_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.link("openai", BAD_KEY, "o1")
    assert (result.ok, result.saved, result.message) == (False, False, KEY_BAD_CHARACTERS)
    assert _count(session) == 0


def test_link_with_a_blank_key_over_a_stored_non_ascii_key_writes_nothing(
    service: ProviderService, session: Session
) -> None:
    stored = _store_bad_key(session)
    result = service.link("openai", "", "o2")
    assert (result.ok, result.saved, result.message) == (False, False, KEY_BAD_CHARACTERS)
    row = _row(session, "openai")
    assert row is not None
    assert (row.api_key_enc, row.chosen_model) == (stored, "o1")


def test_a_stored_non_ascii_key_gives_no_finder_or_classifier(session: Session) -> None:
    def refuse(*_: object) -> NoReturn:
        raise AssertionError("no adapter may be built for a non-ASCII key")

    _store_bad_key(session)
    service = ProviderService(session, TEST_SECRET_KEY, refuse, refuse)
    assert service.finder() is None
    assert service.classifier() is None


def test_rejected_key_gives_the_auth_error_text(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    finder.rejected_keys = {"sk-bad"}
    with pytest.raises(LlmAuthError, match="Anthropic rejected the API key"):
        service.check_key("anthropic", "sk-bad")
    with pytest.raises(LlmAuthError, match="OpenAI rejected the API key"):
        service.check_key("openai", "sk-bad")


def test_unavailable_provider_gives_its_text(session: Session) -> None:
    class Down(FakeUrlFinder):
        def list_models(self) -> list[ModelInfo]:
            raise LlmUnavailableError("Gemini")

    service = ProviderService(session, TEST_SECRET_KEY, lambda *_: Down())
    result = service.link("gemini", "k", None)
    assert (result.ok, result.message) == (False, "Gemini is unavailable")
    assert _count(session) == 0


def test_a_key_with_no_chat_models_is_an_error_and_stores_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    finder.models = [ModelInfo("text-embedding-3-large", 1, True)]
    with pytest.raises(NoChatModelsError) as info:
        service.check_key("openai", "k")
    assert info.value.user_message == NO_CHAT_MODELS.format(name="OpenAI")
    result = service.link("openai", "k", None)
    assert (result.ok, result.message) == (False, NO_CHAT_MODELS.format(name="OpenAI"))
    assert _count(session) == 0


def test_link_encrypts_key_and_stores_the_chosen_model(
    service: ProviderService, session: Session
) -> None:
    result = service.link("openai", "sk-secret-ABCD1234", "o2")
    assert (result.ok, result.message, result.saved, result.model) == (
        True,
        PROVIDER_SAVED,
        True,
        "o2",
    )
    row = _row(session, "openai")
    assert row is not None
    assert row.api_key_enc != "sk-secret-ABCD1234"
    assert decrypt(TEST_SECRET_KEY, row.api_key_enc) == "sk-secret-ABCD1234"
    assert row.chosen_model == "o2"
    assert service.linked_name() == "openai"
    assert service.active_name() == "openai"
    assert service.active_display_name() == "OpenAI"
    assert service.model_missing_display_name() is None


def test_link_with_no_model_checks_the_key_and_stores_none(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    result = service.link("anthropic", "sk-typed", None)
    assert (result.ok, result.saved, result.model) == (True, True, None)
    assert finder.key_checks == ["sk-typed"]
    assert _models(session) == {"anthropic": None}
    assert service.linked_name() == "anthropic"
    assert service.active_name() is None
    assert service.model_missing_display_name() == "Anthropic"
    assert service.finder() is None
    assert service.classifier() is None


def test_link_with_a_blank_model_is_no_model(service: ProviderService, session: Session) -> None:
    service.link("anthropic", "k", "  ")
    assert _models(session) == {"anthropic": None}


def test_link_with_an_unlisted_model_stores_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.link("anthropic", "k", "made-up")
    assert (result.ok, result.saved, result.model_invalid) == (False, False, True)
    assert result.choices is not None
    assert _count(session) == 0


def test_rejected_key_at_link_stores_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    finder.rejected_keys = {"sk-bad"}
    result = service.link("anthropic", "sk-bad", None)
    assert (result.ok, result.saved) == (False, False)
    assert result.message == "Anthropic rejected the API key"
    assert finder.key_checks == ["sk-bad"]
    assert _count(session) == 0


def test_blank_key_with_nothing_stored_writes_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.link("openai", "", None)
    assert (result.ok, result.key_missing, result.message) == (False, True, ENTER_API_KEY)
    assert _count(session) == 0


def test_blank_key_keeps_the_stored_key_and_takes_the_new_model(
    service: ProviderService, session: Session
) -> None:
    service.link("openai", "sk-keep-9999", "o1")
    before = _row(session, "openai")
    assert before is not None
    stored = before.api_key_enc
    result = service.link("openai", "", "o2")
    assert result.ok
    after = _row(session, "openai")
    assert after is not None
    assert (after.api_key_enc, after.chosen_model) == (stored, "o2")


def test_second_provider_is_refused_and_the_first_is_unchanged(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    service.link("openai", "k1", "o1")
    finder.key_checks.clear()
    result = service.link("gemini", "k2", None)
    assert (result.ok, result.refused) == (False, True)
    assert result.message == "Remove OpenAI before linking another provider"
    assert finder.key_checks == []
    assert _models(session) == {"openai": "o1"}


def test_the_linked_provider_can_be_saved_again(service: ProviderService, session: Session) -> None:
    service.link("openai", "k1", None)
    assert service.link("openai", "k2", "o1").ok
    assert _count(session) == 1


def test_delete_unlinks_and_allows_another_provider(
    service: ProviderService, session: Session
) -> None:
    service.link("openai", "k1", "o1")
    service.delete("openai")
    assert _count(session) == 0
    assert service.linked_name() is None
    assert service.link("gemini", "k2", None).ok


def test_delete_of_an_unlinked_provider_is_quiet(
    service: ProviderService, session: Session
) -> None:
    service.link("openai", "k1", "o1")
    service.delete("gemini")
    assert _models(session) == {"openai": "o1"}


def test_view_shows_masked_key_and_chosen_model(service: ProviderService) -> None:
    service.link("openai", "sk-secret-ABCD1234", "o1")
    view = next(v for v in service.views() if v.name == "openai")
    assert (view.linked, view.masked_key, view.chosen_model) == (True, "••••1234", "o1")


def test_unknown_provider_raises(service: ProviderService) -> None:
    with pytest.raises(UnknownProviderError):
        service.link("nope", "k", None)
    with pytest.raises(UnknownProviderError):
        service.check_key("nope", "k")


def test_unknown_provider_raises_for_delete(service: ProviderService) -> None:
    with pytest.raises(UnknownProviderError):
        service.delete("nope")


def test_finder_is_none_without_a_linked_provider(service: ProviderService) -> None:
    assert service.finder() is None


def test_finder_uses_the_chosen_model_and_decrypted_key(
    service: ProviderService, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    service.link("openai", "sk-live", "o2")
    factory_calls.clear()
    assert service.finder() is not None
    assert factory_calls == [("openai", "sk-live", "o2")]


def test_a_stored_model_survives_without_being_listed(
    service: ProviderService, session: Session, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    session.add(
        LlmProvider(
            provider="gemini", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live"), chosen_model="old"
        )
    )
    session.commit()
    view = next(v for v in service.views() if v.name == "gemini")
    assert view.chosen_model == "old"
    assert service.finder() is not None
    assert factory_calls == [("gemini", "sk-live", "old")]


def test_finder_is_none_when_the_model_is_null_and_makes_no_call(
    service: ProviderService, session: Session, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    session.add(LlmProvider(provider="gemini", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live")))
    session.commit()
    assert service.finder() is None
    assert factory_calls == []
    assert _models(session) == {"gemini": None}


def test_finder_is_none_for_an_unreadable_key(service: ProviderService, session: Session) -> None:
    session.add(
        LlmProvider(
            provider="openai",
            api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"),
            chosen_model="o1",
        )
    )
    session.commit()
    assert service.finder() is None


def test_finder_is_none_after_delete(service: ProviderService) -> None:
    service.link("openai", "k", "o1")
    service.delete("openai")
    assert service.finder() is None


def _linked(service: ProviderService, finder: FakeUrlFinder, model: str | None = "a") -> None:
    finder.models = [ModelInfo("a", 1, True), ModelInfo("b", 2, True)]
    service.link("anthropic", "sk-stored", model)


def test_choices_for_stored_selects_the_stored_model(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    found = service.choices_for_stored("anthropic")
    assert [model.id for model in found.models] == ["b", "a"]
    assert found.selected == "a"
    assert finder.key_checks[-1] == "sk-stored"


def test_choices_for_stored_falls_back_when_the_model_is_no_longer_listed(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    finder.models = [ModelInfo("b", 2, True), ModelInfo("c", 3, True)]
    assert service.choices_for_stored("anthropic").selected == "c"


def test_choices_for_stored_with_nothing_linked(service: ProviderService) -> None:
    with pytest.raises(ApiKeyMissingError):
        service.choices_for_stored("anthropic")


def test_choices_for_stored_with_a_rejected_key(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    finder.rejected_keys = {"sk-stored"}
    with pytest.raises(LlmAuthError):
        service.choices_for_stored("anthropic")


def test_change_model_stores_only_the_model(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    row = _row(session, "anthropic")
    assert row is not None
    before = row.api_key_enc
    result = service.change_model("anthropic", "b")
    assert (result.ok, result.saved, result.message) == (True, True, PROVIDER_SAVED)
    row = _row(session, "anthropic")
    assert row is not None
    assert (row.chosen_model, row.api_key_enc) == ("b", before)
    assert decrypt(TEST_SECRET_KEY, row.api_key_enc) == "sk-stored"


def test_change_model_refuses_a_model_that_is_not_listed(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    for model in ("zzz", "", "  "):
        result = service.change_model("anthropic", model)
        assert (result.ok, result.model_invalid) == (False, True)
        assert result.choices is not None
    assert _models(session) == {"anthropic": "a"}


def test_change_model_with_a_rejected_key_changes_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    _linked(service, finder)
    finder.rejected_keys = {"sk-stored"}
    result = service.change_model("anthropic", "b")
    assert (result.ok, result.message) == (False, "Anthropic rejected the API key")
    assert _models(session) == {"anthropic": "a"}


def test_change_model_when_not_linked_creates_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.change_model("anthropic", "b")
    assert (result.ok, result.key_missing) == (False, True)
    assert _count(session) == 0


def test_change_model_for_an_unknown_provider(service: ProviderService) -> None:
    with pytest.raises(UnknownProviderError):
        service.change_model("nope", "b")
