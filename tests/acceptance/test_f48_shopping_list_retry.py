"""Change PRD 006, C9: recipes that missed the shopping list are retried on the next save."""

import httpx
import pytest

from tests.acceptance.helpers import page, plan_id, post_plan

LIST_NAME = f"Mealie Manager 2026-12-01{chr(0x2013)}2026-12-05"
NOTHING_NEW = f"Nothing new to save {chr(0x2014)} every entry is already in Mealie"


@pytest.mark.skip(reason="pending: F48 shopping list retry")
def test_f48_a_recipe_that_missed_the_list_is_added_on_the_next_save(
    app, logged_in_client, fake_mealie
):
    """PRD C9: the first save writes all 5 entries but adding "Chili" times out → "Saved 5 of 5
    entries" with "Shopping list failed — <error>". Save again → "Chili" is added to the same
    list and the other 4 are not added again. Save once more → "Nothing new to save"."""
    names = ["Chili", "Stew", "Curry", "Soup", "Pie"]
    recipes = [fake_mealie.add_recipe(name, [f"{name} base", "rice"]) for name in names]
    chili = recipes[0]
    timing_out = [True]

    def handle(request: httpx.Request) -> httpx.Response:
        if timing_out[0] and request.url.path.endswith(f"/recipe/{chili.id}"):
            raise httpx.ReadTimeout("timed out", request=request)
        response: httpx.Response = fake_mealie.handle(request)
        return response

    app.state.mealie_transport = httpx.MockTransport(handle)
    created = post_plan(logged_in_client, start="2026-12-01", days=5)
    save = f"/plans/{plan_id(created)}/save"

    first = page(logged_in_client.post(save)).text("save-status")

    assert "Saved 5 of 5 entries" in first
    assert f"Shopping list failed {chr(0x2014)} " in first
    (shopping,) = fake_mealie.shopping_lists
    assert sorted(shopping.recipe_ids) == sorted(r.id for r in recipes if r is not chili)

    timing_out[0] = False
    second = page(logged_in_client.post(save)).text("save-status")

    assert f"Shopping list: {LIST_NAME}" in second
    assert len(fake_mealie.shopping_lists) == 1
    assert sorted(shopping.recipe_ids) == sorted(r.id for r in recipes)
    assert len(fake_mealie.mealplans) == 5

    third = page(logged_in_client.post(save)).text("save-status")

    assert third == NOTHING_NEW
    assert sorted(shopping.recipe_ids) == sorted(r.id for r in recipes)
