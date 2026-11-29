import pytest

from tests.fakes.fake_llm import FakeLlmAuthError, FakeUrlFinder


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


def test_defaults_are_empty() -> None:
    finder = FakeUrlFinder()
    assert finder.urls == []
    assert finder.reply_text is None
    assert finder.find_recipe_urls([], 1, []) == []


def test_rejected_keys_fail_check_key() -> None:
    finder = FakeUrlFinder(api_key="sk-bad")
    finder.check_key()
    finder.rejected_keys.add("sk-bad")
    with pytest.raises(FakeLlmAuthError):
        finder.check_key()
    with pytest.raises(FakeLlmAuthError):
        finder.find_recipe_urls([], 1, [])
    assert finder.calls == []
