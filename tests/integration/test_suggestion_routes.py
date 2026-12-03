"""Approve, deny and find-more routes for web suggestions (F07)."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from mealie_manager.db.models import DeniedUrl, SiteRule, Suggestion
from tests.acceptance.helpers import (
    PASSWORD,
    add_page,
    kind,
    link_provider,
    page,
    plan_id,
    post_plan,
    set_password,
    set_planning,
    slot,
    suggestion_id,
    suggestions,
)
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
URL2 = "https://www.seriouseats.com/chicken-pepper-skillet"
HX = {"HX-Request": "true"}


def _propose(
    client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> tuple[int, int]:
    """A two-day plan with one suggestion; returns (plan id, suggestion id)."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"])
    add_page(fake_mealie, URL, "Chicken rice bowl", ["chicken", "rice"], servings=2)
    fake_finder.urls = [URL]
    link_provider(client)
    response = post_plan(client, start="2026-12-01", days=2)
    (row,) = suggestions(page(response))
    return plan_id(response), suggestion_id(row)


def _statuses(app: FastAPI) -> list[str]:
    with app.state.session_factory() as session:
        return [row.status for row in session.scalars(select(Suggestion).order_by(Suggestion.id))]


def _guest(app: FastAPI) -> TestClient:
    return TestClient(app)


def test_guest_is_redirected_from_every_review_route(
    logged_in_client: TestClient, app: FastAPI
) -> None:
    guest = _guest(app)
    for path in (
        "/suggestions/1/approve",
        "/suggestions/1/deny",
        "/plans/1/suggestions/find",
        "/settings/denied-urls/clear",
    ):
        response = guest.post(path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/login"


def test_approve_imports_and_shows_the_placement(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, number = _propose(logged_in_client, fake_mealie, fake_finder)
    response = logged_in_client.post(f"/suggestions/{number}/approve")
    assert response.status_code == 200
    doc = page(response)
    (row,) = suggestions(doc)
    assert row.get("data-status") == "approved"
    assert doc.text("suggestion-status").startswith("Imported Chicken rice bowl and added it to")
    imported = [r for r in fake_mealie.recipes if r.org_url == URL]
    assert len(imported) == 1
    day = row.get("data-placement")[:10]
    assert kind(slot(doc, day)) == "recipe"
    assert not doc.has(f"approve-{number}")
    assert page(logged_in_client.get(f"/plans/{created}")).has("plan-heading")


def test_auto_imported_suggestion_shows_a_label_and_no_forms(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})
    _propose_auto(logged_in_client, fake_mealie, fake_finder)


def _propose_auto(client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice", "peppers"])
    add_page(fake_mealie, URL, "Chicken rice bowl", ["chicken", "rice"], servings=2)
    fake_finder.urls = [URL]
    link_provider(client)
    doc = page(post_plan(client, start="2026-12-01", days=2))
    (row,) = suggestions(doc)
    number = suggestion_id(row)
    assert row.get("data-status") == "auto_imported"
    assert doc.text("suggestion-state").startswith("Auto-imported")
    assert not doc.has(f"approve-{number}")
    assert not doc.has(f"deny-{number}")


def test_second_approve_makes_no_request(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    logged_in_client.post(f"/suggestions/{number}/approve")
    before = len(fake_mealie.requests)
    response = logged_in_client.post(f"/suggestions/{number}/approve")
    assert response.status_code == 200
    assert page(response).text("suggestion-status") == "Already imported"
    assert len(fake_mealie.requests) == before


def test_failed_import_shows_the_error_and_stays_pending(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    del fake_mealie.pages[URL]
    response = logged_in_client.post(f"/suggestions/{number}/approve")
    assert response.status_code == 200
    doc = page(response)
    assert doc.text("suggestion-status") == (
        "Could not import Chicken rice bowl: Mealie returned an error (400)"
    )
    (row,) = suggestions(doc)
    assert row.get("data-status") == "pending"
    assert _statuses(app) == ["pending"]


READBACK = (
    "Imported Chicken rice bowl, but couldn't read it back from Mealie:"
    " Mealie returned an error (500). Approve again to finish"
)


def _creates(fake_mealie: FakeMealie) -> int:
    return sum(1 for r in fake_mealie.requests if r.url.path == "/api/recipes/create/url")


def _read_back_failed(
    client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> tuple[int, int]:
    """A suggestion Mealie imported but could not return; (plan id, suggestion id)."""
    created, number = _propose(client, fake_mealie, fake_finder)
    fake_mealie.fail_detail_on("chicken-rice-bowl")
    client.post(f"/suggestions/{number}/approve")
    return created, number


@pytest.mark.parametrize("headers", [{}, HX])
def test_read_back_failure_shows_on_the_card_only(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    headers: dict[str, str],
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    fake_mealie.fail_detail_on("chicken-rice-bowl")
    response = logged_in_client.post(f"/suggestions/{number}/approve", headers=headers)
    assert response.status_code == 200
    doc = page(response)
    (message,) = doc.all("suggestion-readback")
    assert message.text == READBACK
    assert message.get("role") == "status"
    (card,) = suggestions(doc)
    assert card.testid == f"suggestion-{number}"
    assert card.get("data-status") == "pending"
    assert READBACK in card.text
    assert doc.elements.index(card) < doc.elements.index(message)
    assert not doc.has("suggestion-status")
    assert "Could not import" not in response.text
    assert doc.has(f"approve-{number}")
    assert doc.has(f"deny-{number}")


def test_find_more_keeps_the_read_back_message(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _read_back_failed(logged_in_client, fake_mealie, fake_finder)
    add_page(fake_mealie, URL2, "Chicken peppers", ["chicken", "peppers"])
    fake_finder.urls = [URL, URL2]
    response = logged_in_client.post(f"/plans/{created}/suggestions/find", headers=HX)
    doc = page(response)
    assert len(suggestions(doc)) == 2
    assert doc.text("suggestion-readback") == READBACK
    assert _creates(fake_mealie) == 1


def test_regenerate_drops_an_unread_import(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _read_back_failed(logged_in_client, fake_mealie, fake_finder)
    fake_finder.urls = []
    response = logged_in_client.post(f"/plans/{created}/regenerate")
    assert response.status_code == 200
    assert not page(response).has("suggestion-readback")
    with app.state.session_factory() as session:
        rows = session.scalars(select(Suggestion).where(Suggestion.plan_id == created)).all()
        assert list(rows) == []
    assert _creates(fake_mealie) == 1
    assert len([r for r in fake_mealie.recipes if r.org_url == URL]) == 1


def test_approve_returns_the_partial_for_htmx(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    response = logged_in_client.post(f"/suggestions/{number}/approve", headers=HX)
    assert response.text.lstrip().startswith('<section id="plan-grid">')
    assert "<html" not in response.text


def test_deny_remembers_the_url_and_leaves_the_plan(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    response = logged_in_client.post(f"/suggestions/{number}/deny", headers=HX)
    assert response.status_code == 200
    doc = page(response)
    assert (
        doc.text("suggestion-status") == "Denied Chicken rice bowl. It will not be suggested again"
    )
    assert _statuses(app) == ["denied"]
    with app.state.session_factory() as session:
        assert [row.url for row in session.scalars(select(DeniedUrl))] == [URL]
    assert fake_mealie.writes == []
    assert len(fake_mealie.recipes) == 1


def test_decided_cards_have_no_site_checkboxes(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    doc = page(logged_in_client.post(f"/suggestions/{number}/deny", headers=HX))
    assert not doc.has(f"block-site-{number}")
    assert not doc.has(f"allow-site-{number}")


@pytest.mark.parametrize("headers", [{}, HX])
def test_a_host_that_cannot_be_listed_has_no_checkbox_and_changes_no_list(
    logged_in_client: TestClient,
    app: FastAPI,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    headers: dict[str, str],
) -> None:
    url = "https://my_host.example.com/bowl"
    add_page(fake_mealie, url, "Chicken rice bowl", ["chicken", "rice"])
    fake_finder.urls = [url]
    link_provider(logged_in_client)
    created = post_plan(logged_in_client, start="2026-12-01", days=2)
    (row,) = suggestions(page(created))
    number = suggestion_id(row)
    doc = page(logged_in_client.get(f"/plans/{plan_id(created)}"))
    assert doc.has(f"approve-{number}")
    assert not doc.has(f"block-site-{number}")
    assert not doc.has(f"allow-site-{number}")
    response = logged_in_client.post(
        f"/suggestions/{number}/deny", data={"block_site": "on"}, headers=headers
    )
    assert response.status_code == 200
    assert (
        page(response).text("suggestion-status")
        == "Denied Chicken rice bowl. It will not be suggested again"
    )
    with app.state.session_factory() as session:
        assert list(session.scalars(select(SiteRule))) == []


def test_a_flag_other_than_on_is_ignored(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    response = logged_in_client.post(f"/suggestions/{number}/deny", data={"block_site": "yes"})
    assert response.status_code == 200
    with app.state.session_factory() as session:
        assert list(session.scalars(select(SiteRule))) == []


@pytest.mark.parametrize(("action", "field"), [("approve", "allow_site"), ("deny", "block_site")])
def test_guest_with_a_site_flag_is_redirected(
    logged_in_client: TestClient, app: FastAPI, action: str, field: str
) -> None:
    response = _guest(app).post(
        f"/suggestions/1/{action}", data={field: "on"}, follow_redirects=False
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_second_deny_shows_a_status_and_changes_nothing(
    logged_in_client: TestClient, app: FastAPI, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _, number = _propose(logged_in_client, fake_mealie, fake_finder)
    logged_in_client.post(f"/suggestions/{number}/deny")
    response = logged_in_client.post(f"/suggestions/{number}/deny")
    assert response.status_code == 200
    assert page(response).text("suggestion-status") == "Already denied"
    assert _statuses(app) == ["denied"]


def test_unknown_suggestion_or_plan_is_404(logged_in_client: TestClient) -> None:
    assert logged_in_client.post("/suggestions/999/approve").status_code == 404
    assert logged_in_client.post("/suggestions/999/deny").status_code == 404
    assert logged_in_client.post("/plans/999/suggestions/find").status_code == 404


def test_review_without_a_mealie_connection_is_409(app: FastAPI) -> None:
    client = TestClient(app)
    set_password(client, PASSWORD)
    assert client.post("/suggestions/1/approve").status_code == 409
    assert client.post("/suggestions/1/deny").status_code == 409


def test_find_more_adds_a_new_suggestion(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _propose(logged_in_client, fake_mealie, fake_finder)
    add_page(fake_mealie, URL2, "Chicken peppers", ["chicken", "peppers"])
    fake_finder.urls = [URL, URL2]
    response = logged_in_client.post(f"/plans/{created}/suggestions/find", headers=HX)
    assert response.status_code == 200
    assert response.text.lstrip().startswith('<section id="plan-grid">')
    assert len(suggestions(page(response))) == 2


def test_find_more_with_nothing_new_says_so(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _propose(logged_in_client, fake_mealie, fake_finder)
    response = logged_in_client.post(f"/plans/{created}/suggestions/find")
    assert page(response).text("discovery-status") == "No new recipes found"


def test_find_more_searches_once_and_reports_no_shortfall(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _propose(logged_in_client, fake_mealie, fake_finder)
    add_page(fake_mealie, URL2, "Chicken peppers", ["chicken", "peppers"])
    fake_finder.urls = [URL2]
    before = len(fake_finder.calls)
    response = logged_in_client.post(f"/plans/{created}/suggestions/find", headers=HX)
    assert len(fake_finder.calls) == before + 1
    assert len(suggestions(page(response))) == 2
    assert not page(response).has("discovery-status")


def test_find_more_shows_once_with_suggestions_and_after_a_review(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, number = _propose(logged_in_client, fake_mealie, fake_finder)
    assert len(page(logged_in_client.get(f"/plans/{created}")).all("find-more")) == 1
    doc = page(logged_in_client.post(f"/suggestions/{number}/deny", headers=HX))
    assert len(doc.all("find-more")) == 1
    assert len(doc.all("suggestion-status")) == 1


def test_find_more_shows_without_suggestions(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_finder.urls = []
    link_provider(logged_in_client)
    doc = page(post_plan(logged_in_client, days=1))
    assert len(doc.all("find-more")) == 1
    assert not doc.has("suggestions")


@pytest.mark.parametrize("headers", [{}, HX])
def test_find_more_with_nothing_to_search_for_does_nothing(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    headers: dict[str, str],
) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    link_provider(logged_in_client)
    set_planning(logged_in_client, suggestion_count=0)
    created = plan_id(post_plan(logged_in_client, days=1))
    response = logged_in_client.post(f"/plans/{created}/suggestions/find", headers=headers)
    assert response.status_code == 200
    assert fake_finder.calls == []
    assert not [r for r in fake_mealie.requests if r.url.path.endswith("test-scrape-url")]
    doc = page(response)
    assert not doc.has("discovery-status")
    assert len(doc.all("find-more")) == 1


def test_find_more_shows_a_provider_failure(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    created, _ = _propose(logged_in_client, fake_mealie, fake_finder)
    fake_finder.rejected_keys = {"sk-test-1234"}
    response = logged_in_client.post(f"/plans/{created}/suggestions/find")
    assert page(response).text("discovery-status") == "Anthropic rejected the API key"
