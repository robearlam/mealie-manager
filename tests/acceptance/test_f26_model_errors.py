"""Change PRD 003, C7: Anthropic web search works, and model errors are clear.

Contract: the test app's preferred Anthropic list is ``("m1", "m2")`` (see test_f21).
``fake_finder.model_missing = True`` makes the next searches raise ``LlmModelNotFoundError``
the way a provider's 404 on the named model does.
"""

from typing import Any

from tests.acceptance.helpers import add_page, link_provider, page, post_plan, suggestions

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice"


def _library(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    add_page(fake_mealie, URL, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [URL]


def test_f26_web_search_uses_the_chosen_model_and_returns_suggestions(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C7: a mocked Anthropic API that accepts the N1 model → web suggestions appear."""
    _library(fake_mealie, fake_finder)
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")

    response = post_plan(logged_in_client, days=3)

    assert fake_finder.calls[-1].provider == "anthropic"
    assert fake_finder.calls[-1].model == "m1"
    assert len(suggestions(page(response))) == 1
