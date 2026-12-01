from mealie_manager.domain.ingredients import IngredientLabel, resolve, staple_set


def _label(name: str, perishable: bool = False) -> IngredientLabel:
    return IngredientLabel(name, perishable)


def test_no_labels_gives_the_keys_at_weight_one() -> None:
    assert resolve(["rice", "egg"], {}, frozenset()) == {"rice": 1, "egg": 1}


def test_perishable_weighs_two() -> None:
    labels = {"chicken": _label("chicken", True), "rice": _label("rice")}
    assert resolve(["chicken", "rice"], labels, frozenset()) == {"chicken": 2, "rice": 1}


def test_keys_with_one_canonical_name_merge_and_are_perishable_if_either_is() -> None:
    labels = {
        "2 chicken breasts, diced": _label("chicken breast", False),
        "chicken breast": _label("chicken breast", True),
    }
    got = resolve(["2 chicken breasts, diced", "chicken breast"], labels, frozenset())
    assert got == {"chicken breast": 2}


def test_canonical_names_are_normalised() -> None:
    labels = {"a": _label("  Soy   Sauce "), "b": _label("soy sauce")}
    assert resolve(["a", "b"], labels, frozenset()) == {"soy sauce": 1}


def test_staple_by_key_and_by_canonical_name() -> None:
    labels = {"table salt": _label("salt")}
    staples = staple_set(["salt", "oil"])
    assert resolve(["table salt", "oil", "rice"], labels, staples) == {"rice": 1}
    assert resolve(["salt"], {}, staples) == {}


def test_a_staple_not_in_the_recipe_changes_nothing() -> None:
    assert resolve(["rice"], {}, staple_set(["pepper"])) == {"rice": 1}


def test_empty_canonical_name_falls_back_to_the_key() -> None:
    assert resolve(["rice"], {"rice": _label("  ", True)}, frozenset()) == {"rice": 2}
