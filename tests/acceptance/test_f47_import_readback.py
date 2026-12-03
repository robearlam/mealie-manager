"""Change PRD 006, C8: an import Mealie completed is not reported as failed.

Setup: an empty library and a one-dinner plan, so the single suggestion fills 2026-12-01. The
transport times out reading ``/api/recipes/beef-stew`` while ``timing_out`` is set.
"""

from typing import Any

import httpx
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

URL = "https://www.bbcgoodfood.com/recipes/beef-stew"
PREFIX = "Imported Beef Stew, but couldn't read it back from Mealie: "
SUFFIX = ". Approve again to finish"


class _Mealie:
    def __init__(self, app: Any, fake_mealie: Any) -> None:
        self.timing_out = True
        self._fake = fake_mealie
        app.state.mealie_transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        if self.timing_out and request.url.path == "/api/recipes/beef-stew":
            raise httpx.ReadTimeout("timed out", request=request)
        response: httpx.Response = self._fake.handle(request)
        return response


def _setup(client: Any, fake_mealie: Any, fake_finder: Any) -> None:
    add_page(fake_mealie, URL, "Beef Stew", ["beef", "carrot"], servings=2)
    fake_finder.urls = [URL]
    link_provider(client)


def _imports(fake_mealie: Any) -> int:
    return sum(1 for r in fake_mealie.requests if r.url.path == "/api/recipes/create/url")


def _assert_waiting(doc: Any) -> None:
    (card,) = suggestions(doc)
    assert card.get("data-status") == "pending"
    message = doc.text("suggestion-readback")
    assert message.startswith(PREFIX)
    assert message.endswith(SUFFIX)
    assert message in card.text


def _assert_finished(client: Any, fake_mealie: Any, created: int, key: int) -> None:
    done = page(client.post(f"/suggestions/{key}/approve"))

    assert done.text("suggestion-status") == "Imported Beef Stew and added it to 2026-12-01 dinner"
    assert _imports(fake_mealie) == 1
    (imported,) = fake_mealie.recipes
    doc = page(client.get(f"/plans/{created}"))
    assert kind(slot(doc, "2026-12-01")) == "recipe"
    assert recipe_id(slot(doc, "2026-12-01")) == imported.id
    assert suggestions(doc)[0].get("data-status") == "approved"
    assert not doc.has("suggestion-readback")


@pytest.mark.skip(reason="pending: F47 import read-back")
def test_f47_failed_read_back_keeps_the_suggestion_and_approve_finishes_it(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C8: Mealie returns `beef-stew`, reading it back times out → the message, one copy in
    Mealie. Approve again → "Imported Beef Stew and added it to 2026-12-01 dinner", still one."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    mealie = _Mealie(app, fake_mealie)
    created = post_plan(logged_in_client, days=1)
    key = suggestion_id(suggestions(page(created))[0])

    response = logged_in_client.post(f"/suggestions/{key}/approve")

    _assert_waiting(page(response))
    assert "Could not import" not in response.text
    _assert_waiting(page(logged_in_client.get(f"/plans/{plan_id(created)}")))
    assert len(fake_mealie.recipes) == 1

    mealie.timing_out = False
    _assert_finished(logged_in_client, fake_mealie, plan_id(created), key)


@pytest.mark.skip(reason="pending: F47 import read-back")
def test_f47_an_imported_suggestion_cannot_be_denied(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C8: Deny on such a suggestion shows "Already imported, so it can't be denied"."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    _Mealie(app, fake_mealie)
    created = post_plan(logged_in_client, days=1)
    key = suggestion_id(suggestions(page(created))[0])
    logged_in_client.post(f"/suggestions/{key}/approve")

    response = logged_in_client.post(f"/suggestions/{key}/deny")

    doc = page(response)
    assert doc.text("suggestion-status") == "Already imported, so it can't be denied"
    _assert_waiting(doc)


@pytest.mark.skip(reason="pending: F47 import read-back")
def test_f47_allow_listed_import_is_kept_for_review(
    app, logged_in_client, fake_mealie, fake_finder
):
    """PRD C8: for an allow-listed site, the suggestion is kept in the review queue the same way
    instead of being deleted."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    logged_in_client.post("/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"})
    mealie = _Mealie(app, fake_mealie)

    created = post_plan(logged_in_client, days=1)

    doc = page(created)
    _assert_waiting(doc)
    assert len(fake_mealie.recipes) == 1

    mealie.timing_out = False
    key = suggestion_id(suggestions(doc)[0])
    _assert_finished(logged_in_client, fake_mealie, plan_id(created), key)
