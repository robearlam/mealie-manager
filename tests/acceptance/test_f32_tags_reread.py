"""Change PRD 004, N2: tags already on recipes are read once after the upgrade.

Contract for the delivering task: the fixture ``reset_tags_reread`` (tests/conftest.py) puts the app
in the state the previous release left it in: ``app_settings.tags_reread_done`` is false and the
saved recipe copies hold no tags or categories. A detail read is a GET of
``/api/recipes/<slug>`` on ``fake_mealie.requests``.
"""

import re
from typing import Any

import pytest

from tests.acceptance.helpers import kind, page, post_plan, slots
from tests.fakes.fake_mealie import slugify

DETAIL = re.compile(r"^/api/recipes/[^/]+$")


def _detail_reads(fake_mealie: Any) -> int:
    return sum(
        1
        for request in fake_mealie.requests
        if request.method == "GET" and DETAIL.match(request.url.path)
    )


def _names(fake_mealie: Any, response: Any) -> set[str]:
    names_by_id = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    return {
        names_by_id[element.get("data-recipe-id")]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    }


def _library(fake_mealie: Any) -> Any:
    garlic = fake_mealie.add_recipe("Garlic sauce", ["garlic", "cream"])
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    return garlic


@pytest.mark.skip(reason="pending: F32 tags re-read")
def test_f32_the_first_plan_after_the_upgrade_honours_tags_without_an_edit(
    logged_in_client, fake_mealie, reset_tags_reread
):
    """PRD N2: "Garlic sauce" is tagged `Not a meal` in Mealie and the saved copy has no tags (as
    the previous release left it) → the first plan never contains it, though the recipe was not
    edited in Mealie (its `dateUpdated` is unchanged)."""
    garlic = _library(fake_mealie)
    post_plan(logged_in_client, days=3)
    garlic.tags = ["Not a meal"]
    reset_tags_reread()

    response = post_plan(logged_in_client, days=3)

    assert _names(fake_mealie, response) == {"Chicken stir-fry", "Beef stew"}


@pytest.mark.skip(reason="pending: F32 tags re-read")
def test_f32_the_second_plan_makes_no_re_read_requests_for_unchanged_recipes(
    logged_in_client, fake_mealie, reset_tags_reread
):
    """PRD N2: the first plan after the upgrade reads every recipe's detail; the second makes no
    detail requests for unchanged recipes."""
    _library(fake_mealie)
    post_plan(logged_in_client, days=3)
    reset_tags_reread()
    before_first = _detail_reads(fake_mealie)

    post_plan(logged_in_client, days=3)
    after_first = _detail_reads(fake_mealie)
    post_plan(logged_in_client, days=3, seed=2)
    after_second = _detail_reads(fake_mealie)

    assert after_first - before_first == len(fake_mealie.recipes)
    assert after_second == after_first


@pytest.mark.skip(reason="pending: F32 tags re-read")
def test_f32_a_failed_re_read_does_not_block_the_plan_and_is_retried(
    logged_in_client, fake_mealie, reset_tags_reread
):
    """ADR-014: if a recipe's detail read fails, the plan is still produced and the re-read is
    tried again on the next plan. Once it fully succeeds it is not repeated."""
    garlic = _library(fake_mealie)
    post_plan(logged_in_client, days=3)
    garlic.tags = ["Not a meal"]
    reset_tags_reread()
    fake_mealie.fail_detail_on(slugify("Beef stew"))

    failed = post_plan(logged_in_client, days=2)
    fake_mealie.allow_detail_on(slugify("Beef stew"))
    before_retry = _detail_reads(fake_mealie)
    retried = post_plan(logged_in_client, days=2, seed=2)
    after_retry = _detail_reads(fake_mealie)
    post_plan(logged_in_client, days=2, seed=3)

    assert failed.status_code == 200
    assert after_retry - before_retry == len(fake_mealie.recipes)
    assert "Garlic sauce" not in _names(fake_mealie, retried)
    assert _detail_reads(fake_mealie) == after_retry
