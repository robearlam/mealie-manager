from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.llm.registry import PROVIDERS, UnknownProviderError
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.messages import (
    ENTER_API_KEY,
    LINK_PROVIDER_FIRST,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import decrypt, encrypt
from mealie_manager.services.providers import ProviderService
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder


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
def factory_calls() -> list[tuple[str, str, str]]:
    return []


@pytest.fixture
def service(
    session: Session, finder: FakeUrlFinder, factory_calls: list[tuple[str, str, str]]
) -> ProviderService:
    def factory(provider: str, api_key: str, model: str) -> FakeUrlFinder:
        factory_calls.append((provider, api_key, model))
        finder.provider, finder.api_key, finder.model = provider, api_key, model
        return finder

    return ProviderService(session, TEST_SECRET_KEY, factory)


def _row(session: Session, name: str) -> LlmProvider | None:
    session.expire_all()
    return session.get(LlmProvider, name)


def _models(session: Session) -> dict[str, str | None]:
    session.expire_all()
    return {row.provider: row.model for row in session.scalars(select(LlmProvider)).all()}


def _count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(LlmProvider)) or 0


def test_views_list_every_provider_unlinked(service: ProviderService) -> None:
    views = service.views()
    assert [view.name for view in views] == list(PROVIDERS)
    assert not any(view.linked or view.active for view in views)
    assert [view.model for view in views] == [spec.default_model for spec in PROVIDERS.values()]


def test_save_encrypts_key_and_does_not_check_it(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    result = service.save("openai", "sk-secret-ABCD1234", "gpt-x")
    assert (result.ok, result.message, result.saved) == (True, PROVIDER_SAVED, True)
    row = _row(session, "openai")
    assert row is not None
    assert row.api_key_enc != "sk-secret-ABCD1234"
    assert decrypt(TEST_SECRET_KEY, row.api_key_enc) == "sk-secret-ABCD1234"
    assert row.model == "gpt-x"
    assert finder.key_checks == []
    assert service.active_name() is None


def test_blank_model_and_default_model_are_stored_as_null(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "k1", "")
    assert _models(session) == {"openai": None}
    service.save("openai", "k1", PROVIDERS["openai"].default_model)
    assert _models(session) == {"openai": None}
    service.save("openai", "k1", "  gpt-x ")
    assert _models(session) == {"openai": "gpt-x"}


def test_blank_key_keeps_the_stored_key_and_updates_the_model(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "sk-keep-9999", "")
    before = _row(session, "openai")
    assert before is not None
    stored = before.api_key_enc
    result = service.save("openai", "", "gpt-y")
    assert result.ok
    after = _row(session, "openai")
    assert after is not None
    assert (after.api_key_enc, after.model) == (stored, "gpt-y")


def test_blank_key_with_nothing_stored_writes_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.save("openai", "", "gpt-x")
    assert (result.ok, result.key_missing, result.message) == (False, True, ENTER_API_KEY)
    assert _count(session) == 0


def test_view_shows_masked_key_and_stored_model(service: ProviderService) -> None:
    service.save("openai", "sk-secret-ABCD1234", "gpt-x")
    view = next(v for v in service.views() if v.name == "openai")
    assert view.linked
    assert view.masked_key == "••••1234"
    assert view.model == "gpt-x"
    service.save("openai", "abc", "")
    view = next(v for v in service.views() if v.name == "openai")
    assert view.masked_key == "••••"
    assert view.model == PROVIDERS["openai"].default_model


def test_test_with_typed_key_checks_it_once_and_writes_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    result = service.test("anthropic", "sk-typed", "")
    assert (result.ok, result.message) == (True, PROVIDER_VALID)
    assert finder.key_checks == ["sk-typed"]
    assert _count(session) == 0


def test_test_with_blank_key_uses_the_stored_key(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    service.save("anthropic", "sk-stored", "")
    service.test("anthropic", "", "")
    assert finder.key_checks == ["sk-stored"]


def test_test_with_blank_key_and_nothing_stored(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    result = service.test("anthropic", "", "")
    assert (result.ok, result.key_missing, result.message) == (False, True, ENTER_API_KEY)
    assert finder.key_checks == []


def test_test_with_unreadable_stored_key(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    session.add(
        LlmProvider(provider="anthropic", api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"))
    )
    session.commit()
    result = service.test("anthropic", "", "")
    assert (result.ok, result.key_missing, result.message) == (False, False, STORED_KEY_UNREADABLE)
    assert finder.key_checks == []


def test_rejected_key_gives_the_auth_error_text(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    finder.rejected_keys = {"sk-bad"}
    result = service.test("anthropic", "sk-bad", "")
    assert (result.ok, result.message) == (False, "Anthropic rejected the API key")
    result = service.test("openai", "sk-bad", "")
    assert result.message == "OpenAI rejected the API key"


def test_unavailable_provider_gives_its_text(session: Session) -> None:
    class Down(FakeUrlFinder):
        def check_key(self) -> None:
            raise LlmUnavailableError("Gemini")

    service = ProviderService(session, TEST_SECRET_KEY, lambda *_: Down())
    result = service.test("gemini", "k", "")
    assert (result.ok, result.message) == (False, "Gemini is unavailable")


def test_test_model_falls_back_to_the_default(
    service: ProviderService, factory_calls: list[tuple[str, str, str]]
) -> None:
    service.test("openai", "k", "")
    service.test("openai", "k", "gpt-x")
    assert factory_calls == [
        ("openai", "k", PROVIDERS["openai"].default_model),
        ("openai", "k", "gpt-x"),
    ]


def test_set_active_needs_a_linked_provider(service: ProviderService) -> None:
    result = service.set_active("gemini")
    assert (result.ok, result.message) == (False, LINK_PROVIDER_FIRST.format(name="Gemini"))
    assert service.active_name() is None
    service.save("gemini", "k", "")
    assert service.set_active("gemini").ok
    assert service.active_name() == "gemini"


def test_delete_clears_the_active_provider_only_when_it_matches(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "k1", "")
    service.save("gemini", "k2", "")
    service.set_active("openai")
    service.delete("gemini")
    assert service.active_name() == "openai"
    service.delete("openai")
    assert service.active_name() is None
    assert SettingsRepository(session).get().active_provider is None
    assert _count(session) == 0


def test_delete_of_an_unlinked_provider_is_quiet(service: ProviderService) -> None:
    service.delete("openai")


@pytest.mark.parametrize("method", ["save", "test"])
def test_unknown_provider_raises(service: ProviderService, method: str) -> None:
    with pytest.raises(UnknownProviderError):
        getattr(service, method)("nope", "k", "")


def test_unknown_provider_raises_for_delete_and_active(service: ProviderService) -> None:
    with pytest.raises(UnknownProviderError):
        service.delete("nope")
    with pytest.raises(UnknownProviderError):
        service.set_active("nope")


def test_active_finder_is_none_without_an_active_provider(service: ProviderService) -> None:
    service.save("openai", "k", "")
    assert service.active_finder() is None


def test_active_finder_uses_stored_model_and_decrypted_key(
    service: ProviderService, factory_calls: list[tuple[str, str, str]]
) -> None:
    service.save("openai", "sk-live", "gpt-x")
    service.set_active("openai")
    assert service.active_finder() is not None
    assert factory_calls == [("openai", "sk-live", "gpt-x")]


def test_active_finder_uses_the_default_when_model_is_null(
    service: ProviderService, factory_calls: list[tuple[str, str, str]]
) -> None:
    service.save("gemini", "sk-live", "")
    service.set_active("gemini")
    service.active_finder()
    assert factory_calls == [("gemini", "sk-live", PROVIDERS["gemini"].default_model)]


def test_active_finder_is_none_for_a_dangling_name(
    service: ProviderService, session: Session
) -> None:
    SettingsRepository(session).set_active_provider("openai")
    session.commit()
    assert service.active_finder() is None
    assert service.active_name() is None


def test_active_finder_is_none_for_an_unreadable_key(
    service: ProviderService, session: Session
) -> None:
    session.add(
        LlmProvider(provider="openai", api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"))
    )
    SettingsRepository(session).set_active_provider("openai")
    session.commit()
    assert service.active_finder() is None


def test_deleted_active_provider_gives_no_finder(service: ProviderService) -> None:
    service.save("openai", "k", "")
    service.set_active("openai")
    service.delete("openai")
    assert service.active_finder() is None
