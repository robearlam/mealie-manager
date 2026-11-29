"""PRD feature 11: admin password."""

import pytest

from tests.acceptance.helpers import PASSWORD, login, page, set_password

REDIRECTS = (302, 303, 307)


@pytest.mark.skip(reason="pending: F11 admin password")
def test_f11_first_visit_asks_for_a_password(client):
    """PRD F11: first visit to a new install → the "Set admin password" page."""
    response = client.get("/", follow_redirects=True)

    assert response.status_code == 200
    assert "Set admin password" in response.text


@pytest.mark.skip(reason="pending: F11 admin password")
def test_f11_wrong_password_is_refused(client):
    """PRD F11: wrong password → "Incorrect password", and the user is not logged in."""
    set_password(client)
    client.post("/logout")

    response = login(client, "not the password")

    assert page(response).text("login-error") == "Incorrect password"
    guarded = client.get("/settings", follow_redirects=False)
    assert guarded.status_code in REDIRECTS
    assert guarded.headers["location"].endswith("/login")


@pytest.mark.skip(reason="pending: F11 admin password")
def test_f11_settings_without_a_session_redirects_to_login(client):
    """PRD F11: requesting /settings without a session → redirect to /login."""
    set_password(client)
    client.post("/logout")

    response = client.get("/settings", follow_redirects=False)

    assert response.status_code in REDIRECTS
    assert response.headers["location"].endswith("/login")


@pytest.mark.skip(reason="pending: F11 admin password")
def test_f11_correct_password_gives_a_session(client):
    """PRD F11: after setting the password and logging in, guarded pages load."""
    set_password(client)
    client.post("/logout")

    login(client, PASSWORD)

    assert client.get("/settings", follow_redirects=False).status_code == 200


@pytest.mark.skip(reason="pending: F11 admin password")
def test_f11_logging_out_ends_the_session(client):
    """PRD F11: logging out → the next page request redirects to /login."""
    set_password(client)
    assert client.get("/settings", follow_redirects=False).status_code == 200

    client.post("/logout")

    response = client.get("/settings", follow_redirects=False)
    assert response.status_code in REDIRECTS
    assert response.headers["location"].endswith("/login")


@pytest.mark.skip(reason="pending: F11 admin password")
@pytest.mark.parametrize("path", ["/", "/settings", "/plans/1"])
def test_f11_every_guarded_page_redirects_without_a_session(client, path):
    """PRD F11: every page and API route except login needs a logged-in session."""
    set_password(client)
    client.post("/logout")

    response = client.get(path, follow_redirects=False)

    assert response.status_code in REDIRECTS
    assert response.headers["location"].endswith("/login")
