"""Change PRD 005, C4: the "Approximate plan" notice is removed."""

import pytest

from tests.acceptance.helpers import page, plan_id, post_plan, slots


@pytest.mark.skip(reason="pending: F36 no approximate notice")
def test_f36_a_cut_short_search_shows_no_notice(logged_in_client, fake_mealie, monkeypatch):
    """PRD C4 example: a plan where the search budget ran out → the plan is shown with no
    "Approximate plan" text."""
    for name, ingredients in (
        ("A", ["chicken", "peppers", "rice", "soy sauce"]),
        ("B", ["chicken", "peppers", "tortillas", "onion"]),
        ("C", ["beef mince", "pasta sheets", "tomato", "cheese"]),
        ("D", ["rice", "peppers", "egg", "soy sauce"]),
    ):
        fake_mealie.add_recipe(name, ingredients)
    monkeypatch.setattr("mealie_manager.services.planning.MAX_NODES", 1)

    response = post_plan(logged_in_client, days=3)
    reloaded = logged_in_client.get(f"/plans/{plan_id(response)}")

    assert len(slots(page(response))) == 3
    assert "Approximate plan" not in response.text
    assert "Approximate plan" not in reloaded.text
