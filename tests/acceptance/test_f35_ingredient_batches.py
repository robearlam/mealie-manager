"""Change PRD 005, C3: ingredient classification on a real library, and its named failure.

Contract for the delivering task (ADR-016):
- ``fake_classifier.cut_off_above`` (int or None): an ingredient request with more keys than this
  is logged in ``requests`` and then raises ``LlmTruncatedError``.
- ``fake_classifier.fail_ingredients = True``: every ingredient request is logged and raises a
  provider error; recipe requests still succeed.
"""

import logging
from itertools import product
from string import ascii_lowercase
from typing import Any

import pytest

from tests.acceptance.helpers import link_provider, page, post_plan, slots

NOTICE = "Couldn't sort some ingredients with Anthropic; shared ingredients may be missed for now."
KEY_COUNT = 359


def _large_library(fake_mealie: Any) -> list[str]:
    pairs = product(ascii_lowercase, ascii_lowercase)
    names = [f"zed{a}{b}root" for a, b in list(pairs)[:KEY_COUNT]]
    for start in range(0, KEY_COUNT, 10):
        fake_mealie.add_recipe(f"Recipe {start}", names[start : start + 10])
    return names


def _ingredient_requests(fake_classifier: Any) -> list[Any]:
    return [r for r in fake_classifier.requests if r.kind == "ingredients"]


@pytest.mark.skip(reason="pending: F35 ingredient batches")
@pytest.mark.parametrize("limit", [100, 25])
def test_f35_every_key_is_labelled_when_long_replies_are_cut_off(
    logged_in_client, fake_mealie, fake_classifier, limit
):
    """PRD C3 example: 359 ingredient keys and a provider that cuts off any reply covering more
    than 100 keys → every key gets a label, no notice, and the next plan makes no ingredient
    requests. The limit of 25 is below the batch size, so batches have to be split."""
    names = _large_library(fake_mealie)
    fake_classifier.cut_off_above = limit
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=3)

    assert not page(response).has("classify-notice")
    answered = [r for r in _ingredient_requests(fake_classifier) if len(r.items) <= limit]
    assert sorted(key for r in answered for key in r.items) == sorted(names)
    made = len(_ingredient_requests(fake_classifier))

    post_plan(logged_in_client, days=3)

    assert len(_ingredient_requests(fake_classifier)) == made


@pytest.mark.skip(reason="pending: F35 ingredient batches")
def test_f35_an_ingredient_failure_has_its_own_message(
    logged_in_client, fake_mealie, fake_classifier
):
    """PRD C3 example: every recipe is classified but every ingredient request fails → the plan
    shows "Couldn't sort some ingredients with Anthropic; ..." and not "Couldn't classify some
    recipes…"."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.fail_ingredients = True
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2)

    doc = page(response)
    assert doc.text("classify-notice") == NOTICE
    assert "Couldn't classify some recipes" not in response.text.replace("&#39;", "'")
    assert len(slots(doc)) == 2


@pytest.mark.skip(reason="pending: F35 ingredient batches")
def test_f35_a_failure_is_logged_without_the_key(
    logged_in_client, fake_mealie, fake_classifier, caplog
):
    """PRD C3: each classification failure is written to the app log with the provider, the
    model, the step and the error type, never the key."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_classifier.fail_ingredients = True
    link_provider(logged_in_client)

    with caplog.at_level(logging.WARNING):
        post_plan(logged_in_client, days=1)

    messages = [r.getMessage() for r in caplog.records if r.name.startswith("mealie_manager")]
    wanted = ("anthropic", "m1", "ingredients", "llmunavailableerror")
    assert any(all(part in message.lower() for part in wanted) for message in messages)
    assert "sk-test-1234" not in caplog.text
