from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.llm.registry import PROVIDERS, UnknownProviderError
from mealie_manager.db.models import LlmProvider
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.messages import (
    ENTER_API_KEY,
    PROVIDER_SAVED,
    PROVIDER_VALID,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.security import decrypt, encrypt
from mealie_manager.services.providers import ProviderService
from tests.conftest import TEST_PREFERRED_MODELS, TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder

NONE_AVAILABLE = "None of the models Mealie Manager uses are available to this {name} key"


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    path = tmp_path / "t.db"
    run_migrations(path)
    with make_session_factory(make_engine(path))() as db:
        yield db


@pytest.fixture
def finder() -> FakeUrlFinder:
    return FakeUrlFinder(preferred_models=TEST_PREFERRED_MODELS)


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

    return ProviderService(session, TEST_SECRET_KEY, factory, TEST_PREFERRED_MODELS)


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


def test_test_picks_the_first_preferred_model_and_writes_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    finder.available_models = ["m2", "m1", "other"]
    result = service.test("anthropic", "sk-typed")
    assert (result.ok, result.message, result.model) == (True, PROVIDER_VALID, "m1")
    assert finder.key_checks == ["sk-typed"]
    assert _count(session) == 0


def test_test_picks_the_second_when_only_it_is_available(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    finder.available_models = ["m2"]
    assert service.test("anthropic", "k").model == "m2"


def test_test_lists_models_with_no_model_given(
    service: ProviderService, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    service.test("openai", "k")
    assert factory_calls == [("openai", "k", None)]


def test_test_with_blank_key_uses_the_stored_key(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    service.save("anthropic", "sk-stored")
    finder.key_checks.clear()
    service.test("anthropic", "")
    assert finder.key_checks == ["sk-stored"]


def test_test_with_blank_key_and_nothing_stored(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    result = service.test("anthropic", "")
    assert (result.ok, result.key_missing, result.message) == (False, True, ENTER_API_KEY)
    assert finder.key_checks == []


def test_test_with_unreadable_stored_key(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    session.add(
        LlmProvider(provider="anthropic", api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"))
    )
    session.commit()
    result = service.test("anthropic", "")
    assert (result.ok, result.key_missing, result.message) == (False, False, STORED_KEY_UNREADABLE)
    assert finder.key_checks == []


def test_rejected_key_gives_the_auth_error_text(
    service: ProviderService, finder: FakeUrlFinder
) -> None:
    finder.rejected_keys = {"sk-bad"}
    result = service.test("anthropic", "sk-bad")
    assert (result.ok, result.message) == (False, "Anthropic rejected the API key")
    assert service.test("openai", "sk-bad").message == "OpenAI rejected the API key"


def test_unavailable_provider_gives_its_text(session: Session) -> None:
    class Down(FakeUrlFinder):
        def list_models(self) -> list[str]:
            raise LlmUnavailableError("Gemini")

    service = ProviderService(session, TEST_SECRET_KEY, lambda *_: Down(), TEST_PREFERRED_MODELS)
    result = service.test("gemini", "k")
    assert (result.ok, result.message) == (False, "Gemini is unavailable")


@pytest.mark.parametrize("method", ["test", "save"])
def test_no_preferred_model_available_is_an_error_and_stores_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder, method: str
) -> None:
    finder.available_models = ["something-else"]
    result = getattr(service, method)("anthropic", "k")
    assert (result.ok, result.message) == (False, NONE_AVAILABLE.format(name="Anthropic"))
    assert _count(session) == 0


def test_save_encrypts_key_and_stores_the_chosen_model(
    service: ProviderService, session: Session
) -> None:
    result = service.save("openai", "sk-secret-ABCD1234")
    assert (result.ok, result.message, result.saved, result.model) == (
        True,
        PROVIDER_SAVED,
        True,
        "o1",
    )
    row = _row(session, "openai")
    assert row is not None
    assert row.api_key_enc != "sk-secret-ABCD1234"
    assert decrypt(TEST_SECRET_KEY, row.api_key_enc) == "sk-secret-ABCD1234"
    assert row.chosen_model == "o1"
    assert service.linked_name() == "openai"


def test_rejected_key_at_save_stores_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    finder.rejected_keys = {"sk-bad"}
    result = service.save("anthropic", "sk-bad")
    assert (result.ok, result.saved) == (False, False)
    assert _count(session) == 0


def test_blank_key_with_nothing_stored_writes_nothing(
    service: ProviderService, session: Session
) -> None:
    result = service.save("openai", "")
    assert (result.ok, result.key_missing, result.message) == (False, True, ENTER_API_KEY)
    assert _count(session) == 0


def test_blank_key_keeps_the_stored_key_and_picks_the_model_again(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    service.save("openai", "sk-keep-9999")
    before = _row(session, "openai")
    assert before is not None
    stored = before.api_key_enc
    finder.available_models = ["o2"]
    result = service.save("openai", "")
    assert result.ok
    after = _row(session, "openai")
    assert after is not None
    assert (after.api_key_enc, after.chosen_model) == (stored, "o2")


def test_second_provider_is_refused_and_the_first_is_unchanged(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "k1")
    result = service.save("gemini", "k2")
    assert (result.ok, result.refused) == (False, True)
    assert result.message == "Remove OpenAI before linking another provider"
    assert _models(session) == {"openai": "o1"}


def test_the_linked_provider_can_be_saved_again(service: ProviderService, session: Session) -> None:
    service.save("openai", "k1")
    assert service.save("openai", "k2").ok
    assert _count(session) == 1


def test_delete_unlinks_and_allows_another_provider(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "k1")
    service.delete("openai")
    assert _count(session) == 0
    assert service.linked_name() is None
    assert service.save("gemini", "k2").ok


def test_delete_of_an_unlinked_provider_is_quiet(
    service: ProviderService, session: Session
) -> None:
    service.save("openai", "k1")
    service.delete("gemini")
    assert _models(session) == {"openai": "o1"}


def test_view_shows_masked_key_and_chosen_model(service: ProviderService) -> None:
    service.save("openai", "sk-secret-ABCD1234")
    view = next(v for v in service.views() if v.name == "openai")
    assert (view.linked, view.masked_key, view.chosen_model) == (True, "••••1234", "o1")


@pytest.mark.parametrize("method", ["save", "test"])
def test_unknown_provider_raises(service: ProviderService, method: str) -> None:
    with pytest.raises(UnknownProviderError):
        getattr(service, method)("nope", "k")


def test_unknown_provider_raises_for_delete(service: ProviderService) -> None:
    with pytest.raises(UnknownProviderError):
        service.delete("nope")


def test_finder_is_none_without_a_linked_provider(service: ProviderService) -> None:
    assert service.finder() is None


def test_finder_uses_the_chosen_model_and_decrypted_key(
    service: ProviderService, factory_calls: list[tuple[str, str, str | None]]
) -> None:
    service.save("openai", "sk-live")
    factory_calls.clear()
    assert service.finder() is not None
    assert factory_calls == [("openai", "sk-live", "o1")]


def test_finder_picks_and_stores_a_model_when_it_is_null(
    service: ProviderService,
    session: Session,
    factory_calls: list[tuple[str, str, str | None]],
) -> None:
    session.add(LlmProvider(provider="gemini", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live")))
    session.commit()
    assert service.finder() is not None
    assert factory_calls == [("gemini", "sk-live", None), ("gemini", "sk-live", "g1")]
    assert _models(session) == {"gemini": "g1"}


def test_failed_first_use_pick_raises_and_stores_nothing(
    service: ProviderService, session: Session, finder: FakeUrlFinder
) -> None:
    session.add(LlmProvider(provider="gemini", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live")))
    session.commit()
    finder.available_models = ["x"]
    with pytest.raises(Exception, match="None of the models Mealie Manager uses"):
        service.finder()
    assert _models(session) == {"gemini": None}


def test_finder_is_none_for_an_unreadable_key(service: ProviderService, session: Session) -> None:
    session.add(
        LlmProvider(provider="openai", api_key_enc=encrypt("another-secret-key-xyz" * 2, "k"))
    )
    session.commit()
    assert service.finder() is None


def test_finder_is_none_after_delete(service: ProviderService) -> None:
    service.save("openai", "k")
    service.delete("openai")
    assert service.finder() is None
