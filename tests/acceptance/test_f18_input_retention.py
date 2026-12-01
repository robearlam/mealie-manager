"""Change PRD 003, C1: testing a connection or provider keeps what was typed.

The HTMX Test response replaces only the status line, so the typed URL, provider and key stay in
the browser's fields and the key is never written into the page HTML.
"""

import pytest

from tests.acceptance.helpers import page

HX = {"HX-Request": "true"}


def _is_status_line_only(response_text: str) -> bool:
    return "<input" not in response_text and "<form" not in response_text


@pytest.mark.skip(reason="pending: F18 settings input retention")
def test_f18_mealie_test_replaces_only_the_status_line(authed_client, fake_mealie):
    """PRD C1: typing the URL and a key, then "Test connection" → "Connected" with the version
    and recipe count, and the typed values are not re-rendered or lost (the response holds only
    the status line, and never the key)."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.api_key = "secret-wxyz"

    response = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": fake_mealie.base_url, "api_key": "secret-wxyz"},
        headers=HX,
    )

    assert "Connected" in page(response).text("mealie-status")
    assert fake_mealie.version in page(response).text("mealie-status")
    assert _is_status_line_only(response.text)
    assert "secret-wxyz" not in response.text


@pytest.mark.skip(reason="pending: F18 settings input retention")
def test_f18_mealie_save_after_test_needs_no_retyping(authed_client, fake_mealie):
    """PRD C1: after the test, "Save" saves the typed values without retyping, and the saved
    key is shown only as `••••` plus its last 4."""
    fake_mealie.api_key = "secret-wxyz"
    data = {"base_url": fake_mealie.base_url, "api_key": "secret-wxyz"}
    authed_client.post("/settings/mealie/test", data=data, headers=HX)

    saved = authed_client.post("/settings/mealie", data=data)

    assert saved.status_code == 200
    settings = authed_client.get("/settings")
    assert "••••wxyz" in settings.text
    assert "secret-wxyz" not in settings.text


@pytest.mark.skip(reason="pending: F18 settings input retention")
def test_f18_mealie_failures_keep_the_form_in_the_browser(authed_client, fake_mealie):
    """PRD C1: a 401 and an unreachable URL show their existing messages and re-render only the
    status line, so the typed values stay."""
    rejected = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": fake_mealie.base_url, "api_key": "wrong-key"},
        headers=HX,
    )
    unreachable = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": "https://nowhere.example.org", "api_key": "wrong-key"},
        headers=HX,
    )

    assert "Mealie rejected the API key (401)" in page(rejected).text("mealie-status")
    assert _is_status_line_only(rejected.text)
    assert "Could not reach Mealie at https://nowhere.example.org" in page(unreachable).text(
        "mealie-status"
    )
    assert _is_status_line_only(unreachable.text)
    assert "wrong-key" not in rejected.text + unreachable.text


@pytest.mark.skip(reason="pending: F18 settings input retention")
def test_f18_provider_valid_key_keeps_the_typed_values(logged_in_client, fake_finder):
    """PRD C1: testing an AI provider key → "Valid", and only the status line is replaced."""
    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-good-1234"}, headers=HX
    )

    assert page(response).text("provider-anthropic-status") == "Valid"
    assert _is_status_line_only(response.text)
    assert "sk-good-1234" not in response.text


@pytest.mark.skip(reason="pending: F18 settings input retention")
def test_f18_provider_rejected_key_stays_in_the_field(logged_in_client, fake_finder):
    """PRD C1: testing a bad Anthropic key → "Anthropic rejected the API key", and the key field
    still holds the bad key so it can be corrected (the response never replaces the field)."""
    fake_finder.rejected_keys = {"sk-bad-0000"}

    response = logged_in_client.post(
        "/settings/providers/anthropic/test", data={"api_key": "sk-bad-0000"}, headers=HX
    )

    assert page(response).text("provider-anthropic-status") == "Anthropic rejected the API key"
    assert _is_status_line_only(response.text)
    assert "sk-bad-0000" not in response.text
