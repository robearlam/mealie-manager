import pytest

from mealie_manager.clients.llm.base import (
    LlmAuthError,
    LlmModelNotFoundError,
    LlmModelRejectedError,
)
from tests.fakes.fake_llm import FakeUrlFinder


def test_missing_and_rejected_models_raise_for_that_model_only() -> None:
    finder = FakeUrlFinder(model="gone", missing_models={"gone"}, rejected_models={"bad"})
    with pytest.raises(LlmModelNotFoundError) as missing:
        finder.find_recipe_urls([], 1, [])
    assert str(missing.value) == (
        "Anthropic no longer offers gone. Choose another model in Settings."
    )
    finder.model = "bad"
    with pytest.raises(LlmModelRejectedError) as rejected:
        finder.find_recipe_urls([], 1, [])
    assert str(rejected.value) == (
        "bad can't be used to search the web. Choose another model in Settings."
    )
    assert finder.calls == []
    finder.model = "fine"
    finder.find_recipe_urls([], 1, [])
    finder.model = None
    finder.find_recipe_urls([], 1, [])
    assert len(finder.calls) == 2


def test_records_calls_and_returns_urls() -> None:
    finder = FakeUrlFinder(urls=["https://a.test/r"], provider="openai", model="m")
    result = finder.find_recipe_urls(["leek"], 3, ["bad.test"])
    assert result == ["https://a.test/r"]
    assert len(finder.calls) == 1
    call = finder.calls[0]
    assert (call.provider, call.model) == ("openai", "m")
    assert call.excluded_domains == ("bad.test",)
    assert call.ingredients == ("leek",)
    assert call.count == 3


def test_replies_are_returned_in_call_order_then_empty() -> None:
    finder = FakeUrlFinder(urls=["https://a.test/u"], replies=[["https://a.test/1"], []])
    assert finder.find_recipe_urls([], 1, []) == ["https://a.test/1"]
    assert finder.find_recipe_urls([], 1, [], ["https://a.test/1"]) == []
    assert finder.find_recipe_urls([], 1, []) == []
    assert [call.excluded_urls for call in finder.calls] == [(), ("https://a.test/1",), ()]


def test_defaults_are_empty() -> None:
    finder = FakeUrlFinder()
    assert finder.urls == []
    assert finder.reply_text is None
    assert finder.find_recipe_urls([], 1, []) == []


def test_rejected_keys_raise_the_real_auth_error() -> None:
    finder = FakeUrlFinder(api_key="sk-bad")
    finder.check_key()
    finder.rejected_keys.add("sk-bad")
    with pytest.raises(LlmAuthError) as excinfo:
        finder.check_key()
    assert excinfo.value.user_message == "Anthropic rejected the API key"
    with pytest.raises(LlmAuthError, match="Anthropic rejected the API key"):
        finder.find_recipe_urls([], 1, [])
    assert finder.calls == []


def test_auth_error_uses_the_display_name() -> None:
    finder = FakeUrlFinder(api_key="k", provider="openai", rejected_keys={"k"})
    with pytest.raises(LlmAuthError, match="OpenAI rejected the API key"):
        finder.check_key()


def test_check_key_calls_are_recorded() -> None:
    finder = FakeUrlFinder(api_key="k1")
    finder.check_key()
    finder.api_key = "k2"
    finder.check_key()
    assert finder.key_checks == ["k1", "k2"]
