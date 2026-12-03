"""Change PRD 006, C3: each auto-import is aimed at a slot that is still empty."""

import pytest

from tests.acceptance.helpers import (
    add_page,
    kind,
    link_provider,
    page,
    post_plan,
    recipe_id,
    slot,
)

URLS = [
    "https://www.bbcgoodfood.com/recipes/beef-stew",
    "https://www.bbcgoodfood.com/recipes/lentil-soup",
]


@pytest.mark.skip(reason="pending: F42 auto-import slots")
def test_f42_second_auto_import_fills_the_slot_that_is_still_empty(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3: empty library, 3 dinners from 2026-12-01, 2 people, "same meal next day", allow
    listed site, two pages that each serve 4 → the first fills 12-01 and makes 12-02 leftovers,
    the second fills 12-03. No "has changed" message."""
    add_page(fake_mealie, URLS[0], "Beef Stew", ["beef", "carrot"], servings=4)
    add_page(fake_mealie, URLS[1], "Lentil Soup", ["lentils", "onion"], servings=4)
    fake_finder.urls = list(URLS)
    link_provider(logged_in_client)
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})

    response = post_plan(
        logged_in_client, start="2026-12-01", days=3, people=2, leftovers="same_meal"
    )

    ids = {recipe.org_url: recipe.id for recipe in fake_mealie.recipes}
    assert set(ids) == set(URLS)
    doc = page(response)
    assert kind(slot(doc, "2026-12-01")) == "recipe"
    assert recipe_id(slot(doc, "2026-12-01")) == ids[URLS[0]]
    assert kind(slot(doc, "2026-12-02")) == "leftover"
    assert kind(slot(doc, "2026-12-03")) == "recipe"
    assert recipe_id(slot(doc, "2026-12-03")) == ids[URLS[1]]
    assert "has changed" not in response.text
