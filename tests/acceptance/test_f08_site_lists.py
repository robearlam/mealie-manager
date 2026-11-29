"""PRD feature 8: site allow and deny lists."""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    post_plan,
    requests_mentioning,
    suggestions,
)


def _suggest(client: Any, fake_mealie: Any, fake_finder: Any, url: str) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"])
    add_page(fake_mealie, url, "Web recipe", ["chicken", "rice"])
    fake_finder.urls = [url]
    link_provider(client)


@pytest.mark.skip(reason="pending: F08 site lists")
def test_f08_denied_domain_is_never_fetched_or_shown(logged_in_client, fake_mealie, fake_finder):
    """PRD F08: `allrecipes.com` on the deny list → a suggested
    `https://www.allrecipes.com/recipe/123` is never fetched or shown."""
    url = "https://www.allrecipes.com/recipe/123"
    _suggest(logged_in_client, fake_mealie, fake_finder, url)
    logged_in_client.post("/settings/sites", data={"domain": "allrecipes.com", "rule": "deny"})

    response = post_plan(logged_in_client, days=2)

    assert suggestions(page(response)) == []
    assert requests_mentioning(fake_mealie, "allrecipes.com") == []
    assert all(recipe.org_url != url for recipe in fake_mealie.recipes)


@pytest.mark.skip(reason="pending: F08 site lists")
def test_f08_allowed_domain_is_imported_without_review(logged_in_client, fake_mealie, fake_finder):
    """PRD F08: `bbcgoodfood.com` on the allow list → a suggested recipe from that site is in
    Mealie immediately and does not appear in the review queue."""
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    _suggest(logged_in_client, fake_mealie, fake_finder, url)
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})

    response = post_plan(logged_in_client, days=2)

    assert [recipe for recipe in fake_mealie.recipes if recipe.org_url == url]
    assert [
        element
        for element in suggestions(page(response))
        if element.get("data-status") == "pending"
    ] == []


@pytest.mark.skip(reason="pending: F08 site lists")
def test_f08_unlisted_domain_goes_to_the_review_queue(logged_in_client, fake_mealie, fake_finder):
    """PRD F08: `example-recipes.net` on neither list → the recipe appears in the review
    queue."""
    url = "https://example-recipes.net/chicken-rice"
    _suggest(logged_in_client, fake_mealie, fake_finder, url)

    response = post_plan(logged_in_client, days=2)

    found = suggestions(page(response))
    assert len(found) == 1
    assert found[0].get("data-status") == "pending"
    assert all(recipe.org_url != url for recipe in fake_mealie.recipes)


@pytest.mark.skip(reason="pending: F08 site lists")
def test_f08_domain_moves_between_lists(logged_in_client):
    """PRD F08: adding `bbcgoodfood.com` to the deny list while it is on the allow list → it
    moves to the deny list."""
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})
    assert (
        page(logged_in_client.get("/settings")).one("site-rule-bbcgoodfood.com").get("data-rule")
        == "allow"
    )

    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "deny"})

    doc = page(logged_in_client.get("/settings"))
    entries = doc.all("site-rule-bbcgoodfood.com")
    assert len(entries) == 1
    assert entries[0].get("data-rule") == "deny"


@pytest.mark.skip(reason="pending: F08 site lists")
def test_f08_entry_matches_subdomains(logged_in_client, fake_mealie, fake_finder):
    """PRD F08: an entry matches its domain and every subdomain: `bbcgoodfood.com` matches
    `www.bbcgoodfood.com`."""
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    _suggest(logged_in_client, fake_mealie, fake_finder, url)
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "deny"})

    response = post_plan(logged_in_client, days=2)

    assert suggestions(page(response)) == []
    assert requests_mentioning(fake_mealie, "bbcgoodfood.com") == []
