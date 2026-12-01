from mealie_manager.clients.llm.base import LlmModelNotFoundError, pick_model


def test_first_preferred_wins() -> None:
    assert pick_model(("m1", "m2"), ["m2", "m1", "other"]) == "m1"


def test_second_when_only_it_is_available() -> None:
    assert pick_model(("m1", "m2"), ["m2"]) == "m2"


def test_none_when_neither_is_available() -> None:
    assert pick_model(("m1", "m2"), ["x", "y"]) is None


def test_none_when_nothing_is_available() -> None:
    assert pick_model(("m1", "m2"), []) is None


def test_order_of_available_is_irrelevant() -> None:
    assert pick_model(("m1", "m2"), iter(["m1", "m2"])) == pick_model(("m1", "m2"), ["m2", "m1"])


def test_names_match_exactly() -> None:
    assert pick_model(("m1",), ["m1-20250101", "models/m1"]) is None


def test_missing_model_error_text() -> None:
    error = LlmModelNotFoundError("Anthropic", "m1")
    assert error.user_message == "Anthropic doesn't offer the model Mealie Manager uses (m1)"
