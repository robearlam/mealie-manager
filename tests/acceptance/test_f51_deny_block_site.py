"""Change PRD 007, C2: Deny can also block the site.

Setup: an empty library and a two-dinner plan, so every web page becomes a pending suggestion. The
checkbox is ``block-site-<id>`` (field ``block_site``) on the card (ADR-022).
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    requests_mentioning,
    suggestion_id,
    suggestions,
)

FIRST = "https://www.allrecipes.com/recipe/1"
SECOND = "https://www.allrecipes.com/recipe/2"
ELSEWHERE = "https://www.seriouseats.com/risotto"
TITLES = {FIRST: "Beef Stew", SECOND: "Fish Pie", ELSEWHERE: "Risotto"}
BLOCKED = "Denied Beef Stew and blocked allrecipes.com"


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


def _deny(client: Any, card: Any, block: bool) -> Any:
    data = {"block_site": "on"} if block else {}
    return page(client.post(f"/suggestions/{suggestion_id(card)}/deny", data=data))


@pytest.mark.skip(reason="pending: F51 deny blocks the site")
def test_f51_ticked_deny_blocks_the_site(logged_in_client, fake_mealie, fake_finder):
    """PRD C2: tick "Block allrecipes.com" and press Deny → "Denied <title> and blocked
    allrecipes.com", the site is on Always deny, and a later plan never fetches or shows a page
    from it."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST)
    doc = page(logged_in_client.get(f"/plans/{created}"))
    box = doc.one(f"block-site-{suggestion_id(cards[FIRST])}")
    assert box.get("type") == "checkbox"
    assert box.get("name") == "block_site"
    assert "checked" not in box.attrs
    assert "Block allrecipes.com" in _cards(doc)[FIRST].text

    done = _deny(logged_in_client, cards[FIRST], block=True)

    assert done.text("suggestion-status") == BLOCKED
    settings = page(logged_in_client.get("/settings"))
    assert settings.one("site-rule-allrecipes.com").get("data-rule") == "deny"

    later = "https://www.allrecipes.com/recipe/99"
    add_page(fake_mealie, later, "Another stew", ["beef", "carrot"])
    fake_finder.urls = [later]
    again = page(post_plan(logged_in_client, days=2))

    assert suggestions(again) == []
    assert requests_mentioning(fake_mealie, "allrecipes.com/recipe/99") == []


@pytest.mark.skip(reason="pending: F51 deny blocks the site")
def test_f51_other_pending_suggestions_from_the_site_are_denied_too(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C2: two pending suggestions from `allrecipes.com`, deny one with the box ticked → both
    leave the queue as denied, and neither URL is suggested again."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST, SECOND, ELSEWHERE)

    _deny(logged_in_client, cards[FIRST], block=True)

    after = _cards(page(logged_in_client.get(f"/plans/{created}")))
    assert after[FIRST].get("data-status") == "denied"
    assert after[SECOND].get("data-status") == "denied"
    assert after[ELSEWHERE].get("data-status") == "pending"
    assert fake_mealie.writes == []

    # Even with the site off the list again, the two URLs stay denied.
    logged_in_client.post("/settings/sites/allrecipes.com/delete")
    fake_finder.urls = [FIRST, SECOND]
    again = page(post_plan(logged_in_client, days=2))

    assert suggestions(again) == []


@pytest.mark.skip(reason="pending: F51 deny blocks the site")
def test_f51_unticked_deny_leaves_the_site_lists_alone(logged_in_client, fake_mealie, fake_finder):
    """PRD C2: Deny with the box unticked → "Denied <title>. It will not be suggested again", and
    the site lists are unchanged."""
    created, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST, SECOND)
    assert page(logged_in_client.get(f"/plans/{created}")).has(
        f"block-site-{suggestion_id(cards[FIRST])}"
    )

    done = _deny(logged_in_client, cards[FIRST], block=False)

    assert done.text("suggestion-status") == "Denied Beef Stew. It will not be suggested again"
    assert _cards(done)[SECOND].get("data-status") == "pending"
    assert not page(logged_in_client.get("/settings")).has("site-rule-allrecipes.com")


@pytest.mark.skip(reason="pending: F51 deny blocks the site")
def test_f51_ticked_deny_moves_the_site_off_always_allow(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C2: the site goes on Always deny, which takes it off Always allow."""
    _, cards = _propose(logged_in_client, fake_mealie, fake_finder, FIRST)
    logged_in_client.post("/settings/sites", data={"domain": "allrecipes.com", "rule": "allow"})

    _deny(logged_in_client, cards[FIRST], block=True)

    entries = page(logged_in_client.get("/settings")).all("site-rule-allrecipes.com")
    assert [entry.get("data-rule") for entry in entries] == ["deny"]
