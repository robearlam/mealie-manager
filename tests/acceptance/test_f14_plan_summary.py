"""Change PRD 002, feature 2: plan summary bar."""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    suggestions,
)

A = ("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])
D = ("Pepper fried rice", ["rice", "peppers", "egg", "soy sauce"])


def _shared_library(fake_mealie: Any, extra: list[str] | None = None) -> None:
    """Only A and D, so a 2-dinner plan picks both whatever the seed."""
    for name, ingredients in (A, D):
        fake_mealie.add_recipe(name, [*ingredients, *(extra or [])])


def _counts(doc: Any) -> tuple[str, str, str]:
    return (
        doc.text("summary-to-buy"),
        doc.text("summary-shared"),
        doc.text("summary-leftovers"),
    )


@pytest.mark.skip(reason="pending: F14 plan summary bar")
def test_f14_summary_counts_for_the_shared_ingredients_library(logged_in_client, fake_mealie):
    """PRD change F2: A + D, 2 dinners, leftovers=none → 5 to buy, 3 shared (peppers, rice,
    soy sauce) and 0 from leftovers. Each count element holds only its number."""
    _shared_library(fake_mealie)

    response = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    assert _counts(page(response)) == ("5", "3", "0")


@pytest.mark.skip(reason="pending: F14 plan summary bar")
def test_f14_summary_ignores_staples(logged_in_client, fake_mealie):
    """PRD change F2: to buy excludes staples; `salt` in both recipes changes no count."""
    _shared_library(fake_mealie, extra=["salt"])

    response = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    assert _counts(page(response)) == ("5", "3", "0")


@pytest.mark.skip(reason="pending: F14 plan summary bar")
def test_f14_summary_counts_leftover_slots(logged_in_client, fake_mealie):
    """PRD change F2: people=2, leftovers=same_meal, a dinner with servings=4 → the
    leftovers count is 1."""
    fake_mealie.add_recipe("Monday stew", ["beef", "carrot"], servings=4)
    fake_mealie.add_recipe("Lunch bowl", ["rice", "egg"], servings=2)
    fake_mealie.add_recipe("Tomato soup", ["tomato", "basil"], servings=2)

    response = post_plan(
        logged_in_client,
        start="2026-11-30",
        days=3,
        people=2,
        leftovers="same_meal",
        seed=3,
    )

    doc = page(response)
    assert doc.text("summary-leftovers") == "1"
    assert doc.text("summary-shared") == "0"
    # Two cooked recipes of two distinct ingredients each; the leftover adds none.
    assert doc.text("summary-to-buy") == "4"


@pytest.mark.skip(reason="pending: F14 plan summary bar")
def test_f14_summary_is_shown_when_the_plan_page_is_reloaded(logged_in_client, fake_mealie):
    """ADR-010: the figures are derived, so GET /plans/<id> shows the same counts."""
    _shared_library(fake_mealie)
    created = post_plan(logged_in_client, days=2, people=2, leftovers="none")

    reloaded = logged_in_client.get(f"/plans/{plan_id(created)}")

    assert _counts(page(reloaded)) == ("5", "3", "0")


@pytest.mark.skip(reason="pending: F14 plan summary bar")
def test_f14_review_link_points_at_the_suggestions_section(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD change Compatibility: the suggestion queue stays a section of the plan page and
    the summary bar's "Review" link is an in-page anchor to it."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
    add_page(fake_mealie, url, "Web recipe", ["chicken", "rice"])
    fake_finder.urls = [url]
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert len(suggestions(doc)) == 1
    assert doc.one("summary-review").attrs.get("href") == "#suggestions"
    assert 'id="suggestions"' in response.text
