"""Change PRD 003, N1: the app chooses a light model for each provider.

Contract for the delivering task: the test app's preferred Anthropic list is ``("m1", "m2")``
(an ``Overrides`` entry set in ``tests/conftest.py``). ``fake_finder.available_models`` is the list
of models the key can use; ``None`` means the provider's whole preferred list.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import add_page, link_provider, page, post_plan

NONE_AVAILABLE = "None of the models Mealie Manager uses are available to this Anthropic key"


def _web_library(fake_mealie: Any, fake_finder: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers", "tortillas"])
    url = "https://www.bbcgoodfood.com/recipes/chicken-rice"
    add_page(fake_mealie, url, "Chicken and rice", ["chicken", "rice"])
    fake_finder.urls = [url]


@pytest.mark.skip(reason="pending: F21 model choice")
def test_f21_first_preferred_model_is_chosen_and_used(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD N1: the Anthropic preference list is `[m1, m2]` and the key's model list contains
    `m1` and `m2` → `m1` is stored and used for web search and classification."""
    _web_library(fake_mealie, fake_finder)
    fake_finder.available_models = ["m2", "m1"]

    tested = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-test-1234"}
    )
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")
    post_plan(logged_in_client, days=2)

    assert page(tested).text("provider-anthropic-status") == "Valid"
    assert page(tested).text("provider-model") == "m1"
    assert page(logged_in_client.get("/settings")).text("provider-model") == "m1"
    assert fake_finder.calls[-1].model == "m1"
    assert {request.model for request in fake_classifier.requests} == {"m1"}


@pytest.mark.skip(reason="pending: F21 model choice")
def test_f21_second_preferred_model_is_used_when_only_it_is_available(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD N1: the key's model list contains only `m2` → `m2` is stored."""
    _web_library(fake_mealie, fake_finder)
    fake_finder.available_models = ["m2"]
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")

    post_plan(logged_in_client, days=2)

    assert page(logged_in_client.get("/settings")).text("provider-model") == "m2"
    assert fake_finder.calls[-1].model == "m2"


@pytest.mark.skip(reason="pending: F21 model choice")
def test_f21_no_preferred_model_available_is_an_error_and_saves_nothing(
    logged_in_client, fake_finder
):
    """PRD N1: the key's model list contains neither → "None of the models Mealie Manager uses
    are available to this Anthropic key", on Test and on Save, and nothing is saved."""
    fake_finder.available_models = ["something-else"]

    tested = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-test-1234"}
    )
    saved = logged_in_client.post("/settings/providers/anthropic", data={"api_key": "sk-test-1234"})

    assert page(tested).text("provider-anthropic-status") == NONE_AVAILABLE
    assert page(saved).text("provider-anthropic-status") == NONE_AVAILABLE
    settings = page(logged_in_client.get("/settings"))
    assert not settings.has("provider-card")
    assert settings.has("provider-picker")


@pytest.mark.skip(reason="pending: F21 model choice")
def test_f21_settings_never_show_a_model_field(logged_in_client, fake_finder):
    """PRD N1: settings never show a model field, before or after linking."""
    before = page(logged_in_client.get("/settings"))
    link_provider(logged_in_client, "anthropic", api_key="sk-test-1234")
    after = page(logged_in_client.get("/settings"))

    for doc in (before, after):
        assert doc.named("input", "model") == []
        assert doc.named("select", "model") == []
        assert doc.named("input", "chosen_model") == []
