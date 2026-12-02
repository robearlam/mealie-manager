from mealie_manager.domain.modelchoice import chat_models, choices, recommend
from mealie_manager.domain.models import ModelInfo


def m(model_id: str, created: int | None = None, generates: bool = True) -> ModelInfo:
    return ModelInfo(id=model_id, created=created, generates_content=generates)


def ids(models: list[ModelInfo]) -> list[str]:
    return [model.id for model in models]


def test_anthropic_lists_newest_first_and_recommends_the_newest_haiku() -> None:
    result = choices(
        "anthropic",
        [
            m("claude-haiku-4-5", 10),
            m("claude-haiku-5-5", 20),
            m("claude-sonnet-5-5", 30),
            m("claude-opus-5-5", 40),
        ],
    )
    assert result is not None
    assert ids(list(result.models)) == [
        "claude-opus-5-5",
        "claude-sonnet-5-5",
        "claude-haiku-5-5",
        "claude-haiku-4-5",
    ]
    assert result.recommended == "claude-haiku-5-5"
    assert result.selected == "claude-haiku-5-5"


def test_created_date_beats_id_order() -> None:
    chat = chat_models("anthropic", [m("claude-haiku-9", 10), m("claude-haiku-2", 20)])
    assert ids(chat) == ["claude-haiku-2", "claude-haiku-9"]


def test_ties_on_created_break_by_id_descending() -> None:
    chat = chat_models("anthropic", [m("a", 5), m("b", 5)])
    assert ids(chat) == ["b", "a"]


def test_a_missing_created_date_sorts_everything_by_id_descending() -> None:
    chat = chat_models("gemini", [m("gemini-3-flash", None), m("gemini-3-flash-lite", 99)])
    assert ids(chat) == ["gemini-3-flash-lite", "gemini-3-flash"]


def test_openai_keeps_chat_models_only_and_recommends_mini_never_nano() -> None:
    result = choices(
        "openai",
        [
            m("gpt-6", 30),
            m("gpt-6-mini", 20),
            m("gpt-6-nano", 10),
            m("text-embedding-3-large", 5),
            m("gpt-6-realtime", 25),
            m("gpt-6-audio", 26),
            m("gpt-6-search-preview", 27),
            m("o4", 1),
            m("dall-e-3", 40),
        ],
    )
    assert result is not None
    assert ids(list(result.models)) == ["gpt-6", "gpt-6-mini", "gpt-6-nano", "o4"]
    assert result.recommended == "gpt-6-mini"


def test_openai_with_only_nano_recommends_nothing() -> None:
    assert recommend("openai", chat_models("openai", [m("gpt-6-nano", 1)])) is None


def test_gemini_prefers_flash_lite_then_flash_and_drops_non_generating_models() -> None:
    models = [m("gemini-3-flash"), m("gemini-3-flash-lite"), m("gemini-embedding-3", None, False)]
    result = choices("gemini", models)
    assert result is not None
    assert "gemini-embedding-3" not in ids(list(result.models))
    assert result.recommended == "gemini-3-flash-lite"
    only_flash = choices("gemini", [m("gemini-3-flash"), m("gemini-3-pro")])
    assert only_flash is not None
    assert only_flash.recommended == "gemini-3-flash"


def test_no_family_match_recommends_nothing_and_selects_the_first() -> None:
    result = choices("anthropic", [m("claude-opus-5-5", 40), m("claude-sonnet-5-5", 30)])
    assert result is not None
    assert result.recommended is None
    assert result.selected == "claude-opus-5-5"


def test_no_chat_models_gives_none() -> None:
    assert choices("openai", [m("text-embedding-3-large", 1), m("gpt-6-audio", 2)]) is None
    assert choices("anthropic", []) is None


def test_unknown_provider_filters_only_on_generates_content() -> None:
    chat = chat_models("other", [m("x", 1), m("y", 2, False)])
    assert ids(chat) == ["x"]
    assert recommend("other", chat) is None
