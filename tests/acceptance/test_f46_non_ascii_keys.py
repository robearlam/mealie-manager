"""Change PRD 006, C7: a key with a non-ASCII character gets a readable message.

The stored-key example writes the encrypted column directly, because a key like that can only have
been stored before the upgrade.
"""

import pytest
from sqlalchemy import update

from mealie_manager.db.models import LlmProvider
from mealie_manager.security import encrypt
from tests.acceptance.helpers import check_key, link_provider, link_with_model, page

MESSAGE = "The API key contains characters a key can't have. Paste the key again."
MASKED = chr(0x2022) * 4 + "abcd"
SMART = "sk-abc" + chr(0x201D) + "def"


@pytest.mark.skip(reason="pending: F46 non-ASCII keys")
@pytest.mark.parametrize("route", ["/settings/mealie/test", "/settings/mealie"])
def test_f46_mealie_key_is_refused_before_any_request(authed_client, fake_mealie, route):
    """PRD C7: Mealie key `••••abcd`, Test connection → the message, no 500, no request sent to
    Mealie, and the settings are not saved."""
    response = authed_client.post(route, data={"base_url": fake_mealie.base_url, "api_key": MASKED})

    assert response.status_code < 500
    assert page(response).text("mealie-status") == MESSAGE
    assert MASKED not in response.text
    assert fake_mealie.requests == []
    if route == "/settings/mealie":
        (url_field,) = page(response).named("input", "base_url")
        assert url_field.get("value") == fake_mealie.base_url
    assert not page(authed_client.get("/settings")).has("mealie-card")


@pytest.mark.skip(reason="pending: F46 non-ASCII keys")
@pytest.mark.parametrize("provider", ["openai", "gemini", "anthropic"])
def test_f46_provider_key_is_refused_before_any_request(logged_in_client, fake_finder, provider):
    """PRD C7: a key with a smart quote, Check key → the same message, no dropdown, Save
    disabled, no request sent to the provider; Save stores nothing."""
    response = check_key(logged_in_client, provider, SMART)

    assert response.status_code < 500
    doc = page(response)
    assert doc.text(f"provider-{provider}-status") == MESSAGE
    assert not doc.has("provider-model-select")
    assert doc.one("provider-save").disabled

    saved = link_with_model(logged_in_client, provider, None, SMART)

    assert saved.status_code < 500
    assert not page(logged_in_client.get("/settings")).has("provider-card")
    assert fake_finder.key_checks == []


@pytest.mark.skip(reason="pending: F46 non-ASCII keys")
def test_f46_change_model_refuses_a_stored_non_ascii_key(
    app, logged_in_client, fake_finder, secret_key
):
    """PRD C7: the same check applies on Change model for a stored key."""
    link_provider(logged_in_client)
    with app.state.session_factory() as session:
        session.execute(update(LlmProvider).values(api_key_enc=encrypt(secret_key, SMART)))
        session.commit()
    checks = len(fake_finder.key_checks)

    response = logged_in_client.get(
        "/settings/providers/anthropic/model", headers={"HX-Request": "true"}
    )

    assert response.status_code < 500
    doc = page(response)
    assert any(MESSAGE in element.text for element in doc.elements)
    assert not doc.has("provider-model-select")
    assert len(fake_finder.key_checks) == checks
