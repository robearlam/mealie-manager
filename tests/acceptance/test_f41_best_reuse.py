"""Change PRD 006, C2: a complete search returns the plan with the most reuse."""

import pytest

from tests.acceptance.helpers import kind, link_provider, page, post_plan, slots

LIBRARY = {
    "r0": ["b", "d", "fresh f"],
    "r1": ["d", "fresh e"],
    "r2": ["e", "f", "fresh d"],
    "r3": ["d", "e", "fresh f"],
    "r4": ["b"],
}


@pytest.mark.skip(reason="pending: F41 best reuse")
@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5, 6, 7, 8])
def test_f41_labels_that_merge_names_still_give_the_best_plan(
    logged_in_client, fake_mealie, fake_classifier, seed
):
    """PRD C2: `fresh d`, `fresh e`, `fresh f` are labelled as the perishable `d`, `e`, `f`; plain
    `d`, `e`, `f` are unlabelled. Two dinners, no leftovers → reuse score 6 (only r2 + r3)."""
    for name, ingredients in LIBRARY.items():
        fake_mealie.add_recipe(name, ingredients)
    for letter in ("d", "e", "f"):
        fake_classifier.label(f"fresh {letter}", letter, perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2, leftovers="none", seed=seed)

    names_by_id = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    planned = {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    }
    assert planned == {"r2", "r3"}
