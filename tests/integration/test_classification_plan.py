"""Classification on the plan path, through the HTTP routes (N2)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import Plan
from tests.acceptance.helpers import kind, link_provider, page, plan_id, post_plan, slots
from tests.fakes.fake_llm import FakeClassifier, FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

NOTICE = "Couldn't classify some recipes with Anthropic; they can fill any meal for now."


def _library(fake_mealie: FakeMealie, count: int = 10) -> None:
    for index in range(count):
        fake_mealie.add_recipe(f"Recipe {index}", [f"ingredient {index}", "rice"])


def _kinds(response: object) -> list[str]:
    return [kind(element) for element in slots(page(response)).values()]


def _failed_flags(app: FastAPI) -> list[bool]:
    with app.state.session_factory() as session:
        return list(session.scalars(select(Plan.classification_failed).order_by(Plan.id)))


def test_ten_recipes_one_request_then_cached(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    post_plan(logged_in_client, days=3)
    recipe_requests = [r for r in fake_classifier.requests if r.kind == "recipes"]
    assert len(recipe_requests) == 1
    assert len(recipe_requests[0].items) == 10
    made = len(fake_classifier.requests)
    post_plan(logged_in_client, days=3)
    assert len(fake_classifier.requests) == made


def test_new_keys_and_edited_recipes_are_requested_alone(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    stir_fry = fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    link_provider(logged_in_client)
    post_plan(logged_in_client, days=2)
    made = len(fake_classifier.requests)
    fake_mealie.update_recipe(stir_fry, servings=6)
    post_plan(logged_in_client, days=2)
    later = fake_classifier.requests[made:]
    assert [(r.kind, r.items) for r in later] == [
        ("recipes", ("Chicken stir-fry",)),
        ("dishes", ("Chicken stir-fry",)),
    ]
    made = len(fake_classifier.requests)
    fake_mealie.add_recipe("Recipe new", ["rice", "new ingredient"])
    post_plan(logged_in_client, days=2)
    later = fake_classifier.requests[made:]
    assert [(r.kind, r.items) for r in later] == [
        ("recipes", ("Recipe new",)),
        ("ingredients", ("new ingredient",)),
        ("dishes", ("Recipe new",)),
    ]


def test_a_failed_classification_still_gives_a_full_plan_with_a_notice(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    fake_classifier.fail = True
    response = post_plan(logged_in_client, days=3)
    assert response.status_code == 200
    assert page(response).text("classify-notice") == NOTICE
    assert _kinds(response) == ["recipe"] * 3
    assert _failed_flags(app) == [True]


def test_a_model_rejected_for_classification_still_gives_a_full_plan_with_a_notice(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    fake_classifier: FakeClassifier,
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    fake_finder.rejected_models = {"m1"}
    response = post_plan(logged_in_client, days=3)
    assert fake_classifier.requests
    assert response.status_code == 200
    assert page(response).text("classify-notice") == NOTICE
    assert _kinds(response) == ["recipe"] * 3
    assert _failed_flags(app) == [True]


def test_regenerate_with_a_working_classifier_clears_the_flag_and_notice(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    fake_classifier.fail = True
    created = post_plan(logged_in_client, days=3)
    fake_classifier.fail = False
    number = plan_id(created)
    regenerated = logged_in_client.post(f"/plans/{number}/regenerate")
    assert regenerated.status_code == 200
    assert not page(regenerated).has("classify-notice")
    assert _failed_flags(app) == [False]
    assert not page(logged_in_client.get(f"/plans/{number}")).has("classify-notice")


def test_regenerate_can_set_the_flag(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    created = post_plan(logged_in_client, days=3)
    assert not page(created).has("classify-notice")
    fake_mealie.add_recipe("Another", ["something"])
    fake_classifier.fail = True
    regenerated = logged_in_client.post(f"/plans/{plan_id(created)}/regenerate")
    assert page(regenerated).text("classify-notice") == NOTICE
    assert _failed_flags(app) == [True]


INGREDIENTS_NOTICE = (
    "Couldn't sort some ingredients with Anthropic; shared ingredients may be missed for now."
)


def _ingredient_flags(app: FastAPI) -> list[bool]:
    with app.state.session_factory() as session:
        return list(session.scalars(select(Plan.ingredients_failed).order_by(Plan.id)))


def test_an_ingredient_failure_persists_and_a_working_regenerate_clears_it(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    created = post_plan(logged_in_client, days=3)
    number = plan_id(created)
    assert not page(created).has("classify-notice")

    fake_mealie.add_recipe("Another", ["something"])
    fake_classifier.fail_ingredients = True
    failed = logged_in_client.post(f"/plans/{number}/regenerate")
    assert page(failed).text("classify-notice") == INGREDIENTS_NOTICE
    later = logged_in_client.get(f"/plans/{number}")
    assert page(later).text("classify-notice") == INGREDIENTS_NOTICE
    assert (_failed_flags(app), _ingredient_flags(app)) == ([False], [True])

    fake_classifier.fail_ingredients = False
    cleared = logged_in_client.post(f"/plans/{number}/regenerate")
    assert not page(cleared).has("classify-notice")
    assert _ingredient_flags(app) == [False]
    assert not page(logged_in_client.get(f"/plans/{number}")).has("classify-notice")


def test_the_partial_and_the_full_page_render_the_same_notice(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    fake_classifier.fail = True
    created = post_plan(logged_in_client, days=2)
    number = plan_id(created)
    fake_classifier.fail = True
    partial = logged_in_client.post(f"/plans/{number}/regenerate")
    assert page(partial).text("classify-notice") == page(created).text("classify-notice")


def test_a_successful_run_and_no_provider_show_no_notice(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    _library(fake_mealie)
    unlinked = post_plan(logged_in_client, days=3)
    assert fake_classifier.requests == []
    assert not page(unlinked).has("classify-notice")
    link_provider(logged_in_client)
    linked = post_plan(logged_in_client, days=3)
    assert fake_classifier.requests
    assert not page(linked).has("classify-notice")


def test_a_failed_plan_shows_no_notice_once_the_provider_is_removed(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    _library(fake_mealie)
    link_provider(logged_in_client)
    fake_classifier.fail = True
    created = post_plan(logged_in_client, days=2)
    assert page(created).has("classify-notice")
    logged_in_client.post("/settings/providers/anthropic/delete")
    assert not page(logged_in_client.get(f"/plans/{plan_id(created)}")).has("classify-notice")


def test_hostile_reply_text_is_never_shown(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    fake_classifier.hostile = True
    link_provider(logged_in_client)
    response = post_plan(logged_in_client, days=2)
    assert fake_classifier.hostile_text not in response.text
    assert fake_classifier.hostile_text not in logged_in_client.get("/settings").text


@pytest.mark.parametrize("fail", [False, True])
def test_classification_does_not_change_the_plan(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    fail: bool,
) -> None:
    _library(fake_mealie)
    baseline = post_plan(logged_in_client, days=5, seed=7)
    link_provider(logged_in_client)
    fake_classifier.fail = fail
    classified = post_plan(logged_in_client, days=5, seed=7)

    def names(response: object) -> list[str]:
        return [element.text for element in slots(page(response)).values()]

    assert names(classified) == names(baseline)
