"""PRD feature 1: Mealie connection."""

import pytest

from tests.acceptance.helpers import page


@pytest.mark.skip(reason="pending: F01 Mealie connection")
def test_f01_test_connection_shows_version_and_recipe_count(authed_client, fake_mealie):
    """PRD F01: a valid API key, then "Test connection" → "Connected" with the Mealie version
    and the number of recipes in the library."""
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef lasagne", ["beef mince", "pasta sheets"])

    response = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": fake_mealie.base_url, "api_key": fake_mealie.api_key},
    )

    text = page(response).text("mealie-status")
    assert "Connected" in text
    assert fake_mealie.version in text
    assert "2" in text


@pytest.mark.skip(reason="pending: F01 Mealie connection")
def test_f01_invalid_key_is_rejected_and_not_saved(authed_client, fake_mealie):
    """PRD F01: an invalid key → "Mealie rejected the API key (401)", and the settings are
    not saved."""
    response = authed_client.post(
        "/settings/mealie",
        data={"base_url": fake_mealie.base_url, "api_key": "wrong-key"},
    )

    assert "Mealie rejected the API key (401)" in page(response).text("mealie-status")
    settings = page(authed_client.get("/settings"))
    saved = settings.named("input", "base_url")
    assert all(not (element.attrs.get("value") or "") for element in saved)
    assert not any("Connected" in element.text for element in settings.all("mealie-status"))


@pytest.mark.skip(reason="pending: F01 Mealie connection")
def test_f01_unreachable_url_is_reported(authed_client, fake_mealie):
    """PRD F01: an unreachable URL → "Could not reach Mealie at <url>"."""
    url = "https://nowhere.example.org"

    response = authed_client.post(
        "/settings/mealie/test",
        data={"base_url": url, "api_key": fake_mealie.api_key},
    )

    assert f"Could not reach Mealie at {url}" in page(response).text("mealie-status")
