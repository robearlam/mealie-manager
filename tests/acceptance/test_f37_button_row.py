"""Change PRD 005, C5: Check key and Save sit together in one row at the bottom of the form.

Read from document order: the second button of a row is the element right after the first, and
the status line and Model dropdown come before the row. The Check key reply must carry the
whole row, because it replaces the area that holds it.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import check_key, link_provider, page


def _position(doc: Any, testid: str) -> int:
    return int(doc.elements.index(doc.one(testid)))


@pytest.mark.skip(reason="pending: F37 button row")
def test_f37_check_key_and_a_disabled_save_share_a_row(logged_in_client):
    """PRD C5 example: with no provider linked the form shows Provider, API key, then a row with
    Check key and a disabled Save."""
    doc = page(logged_in_client.get("/settings"))

    check = _position(doc, "provider-check")
    assert _position(doc, "provider-picker") < check
    assert doc.elements.index(doc.named("input", "api_key")[-1]) < check
    assert _position(doc, "provider-anthropic-status") < check
    assert _position(doc, "provider-save") == check + 1
    assert doc.one("provider-save").disabled


@pytest.mark.skip(reason="pending: F37 button row")
def test_f37_after_a_good_check_status_and_model_are_above_the_row(logged_in_client):
    """PRD C5 example: check a good key → the status and Model dropdown appear above that row,
    and Save becomes enabled."""
    response = check_key(logged_in_client)

    doc = page(response)
    check = _position(doc, "provider-check")
    assert _position(doc, "provider-anthropic-status") < check
    assert _position(doc, "provider-model-select") < check
    assert _position(doc, "provider-save") == check + 1
    assert not doc.one("provider-save").disabled
    assert "<form" not in response.text
    assert doc.named("input", "api_key") == []


@pytest.mark.skip(reason="pending: F37 button row")
def test_f37_change_model_shows_dropdown_then_save_and_cancel(logged_in_client):
    """PRD C5: the Change model form uses the same order: dropdown, then Save and Cancel in one
    row."""
    link_provider(logged_in_client)

    doc = page(logged_in_client.get("/settings/providers/anthropic/model"))

    save = _position(doc, "provider-model-save")
    assert _position(doc, "provider-model-select") < save
    assert _position(doc, "provider-model-cancel") == save + 1
