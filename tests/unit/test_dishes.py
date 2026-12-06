import pytest

from mealie_manager.domain.dishes import normalise_dish


def test_trims_lower_cases_and_collapses_spaces() -> None:
    assert normalise_dish("  Chicken \t Fried\n  Rice ") == "chicken fried rice"


@pytest.mark.parametrize("value", ["", "   ", "x" * 81, "ri\x00ce", 5, None, ["rice"]])
def test_bad_values_give_none(value: object) -> None:
    assert normalise_dish(value) is None


def test_length_limits_are_one_to_eighty() -> None:
    assert normalise_dish("x") == "x"
    assert normalise_dish("x" * 80) == "x" * 80
