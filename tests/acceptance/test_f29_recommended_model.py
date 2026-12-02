"""Change PRD 004, N1: the app recommends one model by family, never by exact name.

Each test sets ``fake_finder.models`` (see test_f28) and presses Check key.
"""

import pytest

from tests.acceptance.helpers import (
    Page,
    check_key,
    model_info,
    model_options,
    page,
    selected_model,
)


def _recommended(doc: Page) -> list[str]:
    return [option.get("value") for option in model_options(doc) if "(recommended)" in option.text]


@pytest.mark.skip(reason="pending: F29 recommended model")
def test_f29_anthropic_recommends_the_newest_haiku(logged_in_client, fake_finder):
    """PRD N1: `claude-haiku-4-5` (older), `claude-haiku-5-5` (newer) and `claude-sonnet-5-5` →
    `claude-haiku-5-5` is recommended."""
    fake_finder.models = [
        model_info("claude-haiku-4-5", created=10),
        model_info("claude-haiku-5-5", created=20),
        model_info("claude-sonnet-5-5", created=30),
    ]

    doc = page(check_key(logged_in_client, "anthropic"))

    assert _recommended(doc) == ["claude-haiku-5-5"]
    assert selected_model(doc) == "claude-haiku-5-5"


@pytest.mark.skip(reason="pending: F29 recommended model")
def test_f29_the_created_date_decides_which_is_newest(logged_in_client, fake_finder):
    """PRD N1: "newest" is the provider's created date where the list gives one, so a higher id
    with an older date is not the newest."""
    fake_finder.models = [
        model_info("claude-haiku-9", created=10),
        model_info("claude-haiku-2", created=20),
    ]

    doc = page(check_key(logged_in_client, "anthropic"))

    assert _recommended(doc) == ["claude-haiku-2"]
    assert [option.get("value") for option in model_options(doc)] == [
        "claude-haiku-2",
        "claude-haiku-9",
    ]


@pytest.mark.skip(reason="pending: F29 recommended model")
def test_f29_openai_lists_chat_models_only_and_recommends_the_newest_mini(
    logged_in_client, fake_finder
):
    """PRD N1: `gpt-6`, `gpt-6-mini`, `gpt-6-nano`, `text-embedding-3-large` and `gpt-6-realtime`
    → the dropdown lists `gpt-6`, `gpt-6-mini` and `gpt-6-nano`, and `gpt-6-mini` is
    recommended (never `nano`)."""
    fake_finder.models = [
        model_info("gpt-6", created=30),
        model_info("gpt-6-mini", created=20),
        model_info("gpt-6-nano", created=10),
        model_info("text-embedding-3-large", created=5),
        model_info("gpt-6-realtime", created=25),
    ]

    doc = page(check_key(logged_in_client, "openai", "sk-openai-5555"))

    assert [option.get("value") for option in model_options(doc)] == [
        "gpt-6",
        "gpt-6-mini",
        "gpt-6-nano",
    ]
    assert _recommended(doc) == ["gpt-6-mini"]
    assert selected_model(doc) == "gpt-6-mini"


@pytest.mark.skip(reason="pending: F29 recommended model")
def test_f29_gemini_recommends_flash_lite_then_flash(logged_in_client, fake_finder):
    """PRD N1: `gemini-3-flash` and `gemini-3-flash-lite` → `gemini-3-flash-lite`. With no
    flash-lite, the newest flash. Models that cannot generate content are not listed."""
    fake_finder.models = [
        model_info("gemini-3-flash"),
        model_info("gemini-3-flash-lite"),
        model_info("gemini-embedding-3", generates_content=False),
    ]

    both = page(check_key(logged_in_client, "gemini", "gm-gemini-2222"))

    assert _recommended(both) == ["gemini-3-flash-lite"]
    assert "gemini-embedding-3" not in [option.get("value") for option in model_options(both)]

    fake_finder.models = [model_info("gemini-3-flash"), model_info("gemini-3-pro")]

    only_flash = page(check_key(logged_in_client, "gemini", "gm-gemini-2222"))

    assert _recommended(only_flash) == ["gemini-3-flash"]


@pytest.mark.skip(reason="pending: F29 recommended model")
def test_f29_no_family_match_recommends_nothing_and_selects_the_first(
    logged_in_client, fake_finder
):
    """PRD N1: `claude-opus-5-5` and `claude-sonnet-5-5` only → no model is labelled recommended
    and `claude-opus-5-5` (the first, newest) is selected."""
    fake_finder.models = [
        model_info("claude-opus-5-5", created=40),
        model_info("claude-sonnet-5-5", created=30),
    ]

    doc = page(check_key(logged_in_client, "anthropic"))

    assert _recommended(doc) == []
    assert selected_model(doc) == "claude-opus-5-5"
