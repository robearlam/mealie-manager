import pytest

from mealie_manager.domain.ingredients import (
    ingredient_key,
    ingredient_keys,
    parse_staples,
    staple_set,
)
from mealie_manager.domain.models import IngredientLine


def test_staple_set_normalises() -> None:
    assert staple_set([" Salt ", "Black  Pepper", ""]) == {"salt", "black pepper"}


def test_parse_staples_normalises_and_deduplicates_in_entry_order() -> None:
    assert parse_staples("Salt\n  Olive   Oil\nsalt\n\n") == ("salt", "olive oil")


@pytest.mark.parametrize("text", ["", "\n\n", "  \r\n  "])
def test_parse_staples_blank_text_is_empty(text: str) -> None:
    assert parse_staples(text) == ()


def test_parse_staples_handles_windows_line_endings() -> None:
    assert parse_staples("salt\r\npepper\r\n") == ("salt", "pepper")


def _text(text: str) -> str:
    return ingredient_key(IngredientLine(None, text))


def test_food_name_is_the_key() -> None:
    assert ingredient_key(IngredientLine("  Red Onion ", "2 large onions")) == "red onion"


def test_blank_food_name_falls_back_to_text() -> None:
    assert ingredient_key(IngredientLine("  ", "2 cups flour")) == "flour"


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("2 cups flour", "flour"),
        ("1 1/2 tbsp. olive oil", "olive oil"),
        ("½ tsp salt", "salt"),
        ("1½ cups milk", "milk"),
        ("3 cloves garlic (minced)", "garlic"),
        ("1-2 lb chicken", "chicken"),
        ("1" + chr(0x2013) + "2 lb chicken", "chicken"),
        ("2 cups of flour", "flour"),
        ("salt", "salt"),
        ("A pinch of Salt", "a pinch of salt"),
        ("pinch of salt", "salt"),
        ("1/2 cup  cane   sugar", "cane sugar"),
        ("cane sugar", "cane sugar"),
        ("2.5 kg potatoes", "potatoes"),
        ("2 chopped onions", "chopped onions"),
        ("2 eggs", "eggs"),
    ],
)
def test_text_fallback(text: str, key: str) -> None:
    assert _text(text) == key


@pytest.mark.parametrize("text", ["", "   ", "2 cups", "(optional)", "1/2"])
def test_nothing_left_gives_empty_key(text: str) -> None:
    assert _text(text) == ""


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("chuck beef (, cut into cubes (Note 1))", "chuck beef"),
        ("onion (a (b (c))) chopped", "onion chopped"),
        ("2 onions (chopped", "onions (chopped"),
        ("chuck beef (see (note 1)", "chuck beef (see"),
        ('100 g / 1.5" ginger', "ginger"),
        ("1.2 kg / 2.4lb    chuck beef", "chuck beef"),
        ("500 g/1 lb chicken thighs", "chicken thighs"),
        ("1 cup / 240 ml of milk", "milk"),
        ("500 g / 2 large onions", "large onions"),
        ("1 cup / 1-2 oz / 30 ml milk", "/ 30 ml milk"),
        ("1/2 tsp black pepper", "black pepper"),
        ("2 cups and/or stock", "and/or stock"),
        ("can/tin tomatoes", "can/tin tomatoes"),
        ("1 cup half / half", "half / half"),
    ],
)
def test_text_drops_brackets_and_a_second_measure(text: str, key: str) -> None:
    assert _text(text) == key


def test_food_name_keeps_its_brackets() -> None:
    assert ingredient_key(IngredientLine("Beef (chuck)", "500 g / 1 lb beef")) == "beef (chuck)"


def test_keys_drop_empty_and_deduplicate() -> None:
    lines = [
        IngredientLine("Onion", "1 onion"),
        IngredientLine(None, "2 onion"),
        IngredientLine(None, "   "),
        IngredientLine(None, "1 cup flour"),
    ]
    assert ingredient_keys(lines) == frozenset({"onion", "flour"})
