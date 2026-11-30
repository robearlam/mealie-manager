from fastapi.testclient import TestClient

from mealie_manager.web.messages import INVALID_DOMAIN, INVALID_SITE_RULE, SITE_SAVED
from tests.acceptance.helpers import Page, page


def _rules(client: TestClient) -> dict[str, str]:
    doc = page(client.get("/settings"))
    found: dict[str, str] = {}
    for element in doc.elements:
        if element.testid.startswith("site-rule-"):
            found[element.testid.removeprefix("site-rule-")] = element.get("data-rule")
    return found


def test_guest_is_redirected_from_site_routes(client: TestClient) -> None:
    for path in ("/settings/sites", "/settings/sites/example.com/delete"):
        response = client.post(
            path, data={"domain": "a.com", "rule": "allow"}, follow_redirects=False
        )
        assert response.status_code == 303
        assert response.headers["location"] in ("/login", "/setup")


def test_add_allow_is_listed(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/settings/sites", data={"domain": "bbcgoodfood.com", "rule": "allow"}
    )
    assert response.status_code == 200
    assert page(response).text("sites-status") == SITE_SAVED
    assert _rules(logged_in_client) == {"bbcgoodfood.com": "allow"}


def test_domain_is_normalised(logged_in_client: TestClient) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "WWW.Example.COM", "rule": "deny"})
    assert _rules(logged_in_client) == {"example.com": "deny"}


def test_moving_between_lists_leaves_one_row(logged_in_client: TestClient) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "example.com", "rule": "allow"})
    logged_in_client.post("/settings/sites", data={"domain": "example.com", "rule": "deny"})
    assert _rules(logged_in_client) == {"example.com": "deny"}


def test_delete_removes_entry(logged_in_client: TestClient) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "example.com", "rule": "allow"})
    response = logged_in_client.post("/settings/sites/example.com/delete")
    assert response.status_code == 200
    assert _rules(logged_in_client) == {}


def test_delete_unknown_is_harmless(logged_in_client: TestClient) -> None:
    logged_in_client.post("/settings/sites", data={"domain": "example.com", "rule": "allow"})
    response = logged_in_client.post("/settings/sites/other.com/delete")
    assert response.status_code == 200
    assert _rules(logged_in_client) == {"example.com": "allow"}


def test_invalid_domain_is_422_and_stores_nothing(logged_in_client: TestClient) -> None:
    for bad in ("https://x.com", ""):
        response = logged_in_client.post("/settings/sites", data={"domain": bad, "rule": "allow"})
        assert response.status_code == 422
        assert page(response).text("error-domain") == INVALID_DOMAIN
    assert _rules(logged_in_client) == {}


def test_invalid_rule_is_422_and_stores_nothing(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/settings/sites", data={"domain": "example.com", "rule": "maybe"}
    )
    assert response.status_code == 422
    doc = page(response)
    assert doc.text("error-rule") == INVALID_SITE_RULE
    assert not doc.has("error-domain")
    assert _rules(logged_in_client) == {}


def test_htmx_request_gets_the_partial(logged_in_client: TestClient) -> None:
    response = logged_in_client.post(
        "/settings/sites",
        data={"domain": "example.com", "rule": "allow"},
        headers={"HX-Request": "true"},
    )
    assert response.status_code == 200
    assert "<html" not in response.text
    assert Page(response.text).has("site-rule-example.com")
