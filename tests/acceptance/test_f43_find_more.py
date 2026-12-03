"""Change PRD 006, C4: "Find more" is shown whenever AI is on, even with no suggestions."""

from collections.abc import Sequence

import pytest

from mealie_manager.clients.llm.base import LlmUnavailableError
from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    suggestions,
)

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice"


@pytest.mark.skip(reason="pending: F43 find more")
def test_f43_find_more_after_a_failed_search_finds_suggestions(
    logged_in_client, fake_mealie, fake_finder, monkeypatch
):
    """PRD C4: Make plan while the provider fails → "Anthropic is unavailable", no suggestions
    and a Find more button. Press it with the provider working again → suggestions appear."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [URL]
    link_provider(logged_in_client)

    def unavailable(
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        raise LlmUnavailableError("Anthropic")

    with monkeypatch.context() as patch:
        patch.setattr(fake_finder, "find_recipe_urls", unavailable)
        response = post_plan(logged_in_client, days=1)

    doc = page(response)
    assert "Anthropic is unavailable" in doc.text("discovery-status")
    assert suggestions(doc) == []
    assert len(doc.all("find-more")) == 1

    again = logged_in_client.post(f"/plans/{plan_id(response)}/suggestions/find")

    assert len(suggestions(page(again))) == 1


@pytest.mark.skip(reason="pending: F43 find more")
def test_f43_no_provider_means_no_find_more(logged_in_client, fake_mealie):
    """PRD C4: no AI provider linked → no Find more."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])

    response = post_plan(logged_in_client, days=1)

    assert response.status_code == 200
    assert not page(response).has("find-more")
