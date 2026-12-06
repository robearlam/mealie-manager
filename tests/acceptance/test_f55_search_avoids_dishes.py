"""Change PRD 008, C1: the web-search request lists the library's dish names.

Contract for the delivering task (ADR-023): the names reach the finder through ``avoid_dishes``,
and each ``fake_finder.calls`` entry carries them as ``dish_names`` (sorted and unique).
"""

import pytest

from tests.acceptance.helpers import link_provider, plan_id, post_plan


@pytest.mark.skip(reason="pending: F55 search lists library dishes")
def test_f55_the_search_lists_the_library_dish_names(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C1: "The web-search request also lists the library's dish names and asks for other
    dishes" — on Make plan and on Find more."""
    fake_mealie.add_recipe("Mum's Lasagne", ["pasta", "beef"])
    fake_mealie.add_recipe("Chicken Fried Rice", ["chicken", "rice"])
    fake_mealie.add_recipe("Lasagne", ["pasta", "beef"])
    fake_classifier.dish_name("Mum's Lasagne", "lasagne")
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    expected = ("chicken fried rice", "lasagne")
    assert fake_finder.calls
    assert all(call.dish_names == expected for call in fake_finder.calls)
    searched = len(fake_finder.calls)

    logged_in_client.post(f"/plans/{plan_id(response)}/suggestions/find")

    assert len(fake_finder.calls) > searched
    assert all(call.dish_names == expected for call in fake_finder.calls[searched:])
