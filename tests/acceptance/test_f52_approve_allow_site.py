"""Change PRD 007, C3: Approve can also allow the site.

Setup: an empty library and a two-dinner plan. The checkbox is ``allow-site-<id>`` (field
``allow_site``) on the card (ADR-022).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    recipe_id,
    slot,
    suggestion_id,
    suggestions,
)

FIRST = "https://www.bbcgoodfood.com/recipes/x"
SECOND = "https://www.bbcgoodfood.com/recipes/y"
TITLES = {FIRST: "Beef Stew", SECOND: "Fish Pie"}
RULE = "site-rule-bbcgoodfood.com"


def _propose(client: Any, fake_mealie: Any, fake_finder: Any, *urls: str) -> tuple[int, Any]:
    """The plan id and the card of each URL."""
    for url in urls:
        add_page(fake_mealie, url, TITLES[url], ["beef", "carrot"])
    fake_finder.urls = list(urls)
    link_provider(client)
    response = post_plan(client, days=2)
    cards = _cards(page(response))
    assert set(cards) == set(urls)
    return plan_id(response), cards


def _cards(doc: Any) -> dict[str, Any]:
    return {url: card for card in suggestions(doc) for url in TITLES if url in card.text}


def _approve(client: Any, card: Any, allow: bool) -> Any:
    data = {"allow_site": "on"} if allow else {}
    return page(client.post(f"/suggestions/{suggestion_id(card)}/approve", data=data))


@pytest.mark.skip(reason="pending: F52 approve allows the site")
def test_f52_ticked_approve_imports_and_allows_the_site(logged_in_client, fake_mealie, fake_finder):
    """PRD C3: tick "Always allow bbcgoodfood.com" and press Approve → imported and placed, the
    site is on Always allow, and the next plan imports from it without the queue."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST)
    doc = page(logged_in_client.get(f"/plans/{created}"))
    box = doc.one(f"allow-site-{suggestion_id(cards[FIRST])}")
    assert box.get("type") == "checkbox"
    assert box.get("name") == "allow_site"
    assert "checked" not in box.attrs
    assert "Always allow bbcgoodfood.com" in _cards(doc)[FIRST].text
    placement = cards[FIRST].get("data-placement")

    _approve(logged_in_client, cards[FIRST], allow=True)

    (imported,) = fake_mealie.recipes
    assert imported.org_url == FIRST
    element = slot(page(logged_in_client.get(f"/plans/{created}")), placement[:10], placement[11:])
    assert kind(element) == "recipe"
    assert recipe_id(element) == imported.id
    assert page(logged_in_client.get("/settings")).one(RULE).get("data-rule") == "allow"

    add_page(fake_mealie, SECOND, "Fish Pie", ["fish", "potato"])
    fake_finder.urls = [SECOND]
    again = page(post_plan(logged_in_client, days=2))

    assert [recipe for recipe in fake_mealie.recipes if recipe.org_url == SECOND]
    assert [card for card in suggestions(again) if card.get("data-status") == "pending"] == []


@pytest.mark.skip(reason="pending: F52 approve allows the site")
def test_f52_unticked_approve_leaves_the_site_lists_alone(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3: Approve with the box unticked → today's behaviour, and the site lists are
    unchanged."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST)
    assert page(logged_in_client.get(f"/plans/{created}")).has(
        f"allow-site-{suggestion_id(cards[FIRST])}"
    )

    done = _approve(logged_in_client, cards[FIRST], allow=False)

    assert done.text("suggestion-status").startswith("Imported Beef Stew and added it to ")
    assert not page(logged_in_client.get("/settings")).has(RULE)


@pytest.mark.skip(reason="pending: F52 approve allows the site")
def test_f52_a_failed_import_still_allows_the_site(logged_in_client, fake_mealie, fake_finder):
    """PRD C3: the import fails ("Could not import <title>: <error>") → the site is still added to
    the Always allow list."""
    _, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST)
    fake_mealie.fail_import_on(FIRST)

    done = _approve(logged_in_client, cards[FIRST], allow=True)

    assert done.text("suggestion-status").startswith("Could not import Beef Stew: ")
    assert fake_mealie.recipes == []
    assert page(logged_in_client.get("/settings")).one(RULE).get("data-rule") == "allow"


@pytest.mark.skip(reason="pending: F52 approve allows the site")
def test_f52_other_pending_suggestions_stay_and_the_site_leaves_always_deny(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C3: other pending suggestions from that site stay pending; allowing the site takes it
    off Always deny."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST, SECOND)
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "deny"})

    _approve(logged_in_client, cards[FIRST], allow=True)

    after = _cards(page(logged_in_client.get(f"/plans/{created}")))
    assert after[FIRST].get("data-status") == "approved"
    assert after[SECOND].get("data-status") == "pending"
    assert len(fake_mealie.recipes) == 1
    entries = page(logged_in_client.get("/settings")).all(RULE)
    assert [entry.get("data-rule") for entry in entries] == ["allow"]
