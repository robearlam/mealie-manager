"""Plan routes with web discovery: notice, status flash, regenerate (F02, F06)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import LlmProvider, Suggestion
from mealie_manager.security import encrypt
from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    set_password,
    slots,
    suggestion_id,
    suggestions,
)
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
HX = {"HX-Request": "true"}
NOTICE = "Link an AI provider to find recipes on the web"


def _setup(fake_mealie: FakeMealie, fake_finder: FakeUrlFinder) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice"])
    add_page(fake_mealie, URL, "Web chicken", ["chicken", "rice"])
    fake_finder.urls = [URL]


def test_notice_shows_without_a_provider_and_never_calls_the_finder(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    doc = page(post_plan(logged_in_client))
    assert doc.text("ai-disabled-notice") == NOTICE
    assert not doc.has("discovery-status")
    assert fake_finder.calls == []


def test_notice_is_absent_with_a_provider(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    doc = page(post_plan(logged_in_client))
    assert not doc.has("ai-disabled-notice")
    assert len(suggestions(doc)) == 1


def test_a_provider_with_no_model_gives_a_plan_with_the_model_notice(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
) -> None:
    _setup(fake_mealie, fake_finder)
    with app.state.session_factory() as db:
        db.add(LlmProvider(provider="anthropic", api_key_enc=encrypt(TEST_SECRET_KEY, "sk-live")))
        db.commit()

    response = post_plan(logged_in_client, days=2)

    doc = page(response)
    assert response.status_code == 200
    expected = "Choose a model for Anthropic in Settings to find recipes on the web"
    assert doc.text("model-notice") == expected
    assert not doc.has("ai-disabled-notice")
    assert not doc.has("classify-notice")
    assert not doc.has("discovery-status")
    assert suggestions(doc) == []
    assert fake_finder.calls == []


def test_pending_suggestion_row_shows_its_contract_and_review_buttons(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    beef = fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    link_provider(logged_in_client)
    doc = page(post_plan(logged_in_client, days=2))
    (row,) = suggestions(doc)
    beef_slot = next(
        f"{day.isoformat()}-{meal}"
        for (day, meal), element in slots(doc).items()
        if element.get("data-recipe-id") == beef.id
    )
    assert row.get("data-status") == "pending"
    assert row.get("data-placement") == beef_slot
    assert row.get("data-placement-kind") == "swap"
    assert doc.text("suggestion-title") == "Web chicken"
    assert doc.text("suggestion-site") == "www.bbcgoodfood.com"
    assert doc.text("suggestion-ingredients") == "chicken rice"
    number = suggestion_id(row)
    assert doc.one(f"approve-{number}").get("action") == f"/suggestions/{number}/approve"
    assert doc.one(f"deny-{number}").get("action") == f"/suggestions/{number}/deny"
    assert doc.has("find-more")


def test_reviewed_suggestion_row_has_no_buttons(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    (row,) = suggestions(page(post_plan(logged_in_client)))
    number = suggestion_id(row)
    doc = page(logged_in_client.post(f"/suggestions/{number}/deny"))
    (row,) = suggestions(doc)
    assert row.get("data-status") == "denied"
    assert not doc.has(f"approve-{number}")
    assert not doc.has(f"deny-{number}")
    assert doc.text("suggestion-state") == "Denied"


def test_find_more_is_hidden_without_a_provider(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    created = post_plan(logged_in_client)
    logged_in_client.post("/settings/providers/anthropic/delete")
    assert not page(logged_in_client.get(f"/plans/{plan_id(created)}")).has("find-more")


def test_provider_failure_keeps_the_plan_and_flashes_once(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    fake_finder.rejected_keys = {"sk-test-1234"}
    response = post_plan(logged_in_client)
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("discovery-status") == "Anthropic rejected the API key"
    assert doc.has("slot-2026-12-01-dinner")
    assert suggestions(doc) == []
    again = page(logged_in_client.get(f"/plans/{plan_id(response)}"))
    assert not again.has("discovery-status")
    with app.state.session_factory() as session:
        assert session.scalars(select(Suggestion)).all() == []


def test_regenerate_clears_and_reruns_discovery(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    first = post_plan(logged_in_client)
    assert len(suggestions(page(first))) == 1
    response = logged_in_client.post(f"/plans/{plan_id(first)}/regenerate", headers=HX)
    assert len(suggestions(page(response))) == 1
    assert page(response).text("discovery-status") == "Found 1 of 3 web recipes"
    assert len(fake_finder.calls) == 6  # three searches each for create and regenerate
    with app.state.session_factory() as session:
        assert len(session.scalars(select(Suggestion)).all()) == 1


def test_regenerate_shows_the_provider_failure(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _setup(fake_mealie, fake_finder)
    link_provider(logged_in_client)
    first = post_plan(logged_in_client)
    fake_finder.rejected_keys = {"sk-test-1234"}
    response = logged_in_client.post(f"/plans/{plan_id(first)}/regenerate", headers=HX)
    doc = page(response)
    assert doc.text("discovery-status") == "Anthropic rejected the API key"
    assert suggestions(doc) == []


def test_unauthenticated_post_redirects_to_login(app: FastAPI) -> None:
    set_password(TestClient(app))
    response = TestClient(app).post("/plans", data={"days": "1"}, follow_redirects=False)
    assert response.status_code in {302, 303}
    assert response.headers["location"] == "/login"


def test_mealie_not_connected_skips_discovery(
    authed_client: TestClient, fake_finder: FakeUrlFinder
) -> None:
    link_provider(authed_client)
    response = post_plan(authed_client)
    assert response.status_code == 200
    assert "Connect Mealie in Settings first" in response.text
    assert fake_finder.calls == []
