"""Change PRD 005, C2: "Web suggestions per plan" is a target.

Contract for the delivering task (ADR-016):
- ``fake_finder.replies`` is a list of URL lists, one per web-search call in order. When it is
  non-empty, call *i* returns ``replies[i]`` (an empty list once exhausted); when it is empty,
  every call returns ``urls`` as before.
- Each ``fake_finder.calls`` entry carries ``excluded_urls``.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    post_plan,
    set_planning,
    suggestions,
)

IN_LIBRARY = "https://www.bbcgoodfood.com/recipes/already-owned"
NOT_A_MEAL = "https://www.bbcgoodfood.com/recipes/web-brownies"
GOOD = [f"https://www.seriouseats.com/good-{name}" for name in ("one", "two", "three", "four")]


def _setup(fake_mealie: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Owned dish", ["chicken", "peppers"], org_url=IN_LIBRARY)
    for index, url in enumerate(GOOD):
        add_page(fake_mealie, url, f"Good web recipe {index}", ["chicken", "rice"])


@pytest.mark.skip(reason="pending: F34 web suggestion target")
def test_f34_the_shortfall_is_asked_for_again(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C2 example: target 3; the first search returns 3 URLs, one already in the library and
    one not a meal → the app asks for 2 more, both pass → 3 suggestions and no shortfall."""
    _setup(fake_mealie)
    add_page(fake_mealie, NOT_A_MEAL, "Web brownies", ["chocolate", "flour"])
    fake_classifier.meal_fit("Web brownies")
    first = [IN_LIBRARY, NOT_A_MEAL, GOOD[0]]
    fake_finder.replies = [first, [GOOD[1], GOOD[2]]]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert len(suggestions(doc)) == 3
    assert not doc.has("discovery-status")
    assert [call.count for call in fake_finder.calls] == [3, 2]
    assert set(first) <= set(fake_finder.calls[1].excluded_urls)


@pytest.mark.skip(reason="pending: F34 web suggestion target")
def test_f34_three_searches_at_most_then_the_shortfall_is_shown(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C2 example: target 3; three searches together yield 1 usable page → 1 suggestion and
    "Found 1 of 3 web recipes". No fourth search is made."""
    _setup(fake_mealie)
    fake_finder.replies = [[GOOD[0]], [GOOD[0]], [], [GOOD[1]]]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert doc.text("discovery-status") == "Found 1 of 3 web recipes"
    assert len(fake_finder.calls) == 3


@pytest.mark.skip(reason="pending: F34 web suggestion target")
def test_f34_zero_makes_no_request(logged_in_client, fake_mealie, fake_finder):
    """PRD C2: 0 still turns web suggestions off, and makes no request."""
    _setup(fake_mealie)
    fake_finder.urls = [GOOD[0]]
    link_provider(logged_in_client)
    set_planning(logged_in_client, suggestion_count=0)

    response = post_plan(logged_in_client, days=1)

    assert suggestions(page(response)) == []
    assert fake_finder.calls == []


@pytest.mark.skip(reason="pending: F34 web suggestion target")
def test_f34_empty_slots_add_to_the_target(logged_in_client, fake_mealie, fake_finder):
    """PRD C2: the target is the setting plus one per empty slot (intake: also when the setting
    is 0)."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    link_provider(logged_in_client)
    set_planning(logged_in_client, suggestion_count=0)

    response = post_plan(logged_in_client, days=2)

    assert page(response).text("discovery-status") == "Found 0 of 1 web recipes"
    assert [call.count for call in fake_finder.calls] == [1, 1, 1]
