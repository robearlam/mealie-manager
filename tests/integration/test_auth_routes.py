import logging

import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from mealie_manager.db.repositories import SettingsRepository
from mealie_manager.security import hash_password
from mealie_manager.web.deps import require_login
from tests.acceptance.helpers import PASSWORD, Page, login, set_password

PUBLIC_PATHS = {"/setup", "/login", "/logout", "/healthz"}
GUARDED = ["/", "/settings", "/plans/1"]


def _settings(app: FastAPI) -> tuple[Session, SettingsRepository]:
    session: Session = app.state.session_factory()
    return session, SettingsRepository(session)


def _stored_hash(app: FastAPI) -> str | None:
    session, repo = _settings(app)
    with session:
        return repo.get().admin_password_hash


def test_setup_page_has_fields(client: TestClient) -> None:
    response = client.get("/setup")
    doc = Page(response.text)
    assert response.status_code == 200
    assert "Set admin password" in response.text
    assert [e.attrs["name"] for e in doc.elements if e.tag == "input"] == [
        "password",
        "password_confirm",
    ]


def test_fresh_install_redirects_to_setup(client: TestClient) -> None:
    for path in ("/", "/settings", "/login"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == "/setup"


def test_setup_stores_argon2_hash_and_logs_in(client: TestClient, app: FastAPI) -> None:
    response = set_password(client)
    assert response.status_code == 200 or response.history
    stored = _stored_hash(app)
    assert stored is not None
    assert stored.startswith("$argon2id$")
    assert stored != PASSWORD
    assert client.get("/settings", follow_redirects=False).status_code == 200


def test_setup_redirects_303_to_root(client: TestClient) -> None:
    response = client.post(
        "/setup",
        data={"password": PASSWORD, "password_confirm": PASSWORD},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/"


@pytest.mark.parametrize(
    ("password", "confirm", "testid", "message"),
    [
        ("", "", "error-password", "Enter a password"),
        ("abc", "abd", "error-password_confirm", "Passwords don't match"),
    ],
)
def test_setup_validation(
    client: TestClient, app: FastAPI, password: str, confirm: str, testid: str, message: str
) -> None:
    response = client.post("/setup", data={"password": password, "password_confirm": confirm})
    assert response.status_code == 422
    assert Page(response.text).text(testid) == message
    assert _stored_hash(app) is None


def test_setup_after_setup_redirects_and_keeps_hash(client: TestClient, app: FastAPI) -> None:
    set_password(client)
    before = _stored_hash(app)
    assert client.get("/setup", follow_redirects=False).headers["location"] == "/login"
    response = client.post(
        "/setup",
        data={"password": "other", "password_confirm": "other"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert _stored_hash(app) == before


@pytest.mark.parametrize("password", ["wrong", ""])
def test_login_failure(client: TestClient, password: str) -> None:
    set_password(client)
    client.post("/logout")
    response = login(client, password)
    assert response.status_code == 200
    assert Page(response.text).text("login-error") == "Incorrect password"
    assert "mm_session" not in response.headers.get("set-cookie", "")


def test_login_success_cookie_attributes(client: TestClient) -> None:
    set_password(client)
    client.post("/logout")
    response = client.post("/login", data={"password": PASSWORD}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    cookie = response.headers["set-cookie"].lower()
    assert "mm_session=" in cookie
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "max-age=2592000" in cookie
    assert "secure" not in cookie


def test_tampered_cookie_is_no_session(client: TestClient) -> None:
    set_password(client)
    value = client.cookies["mm_session"]
    # Corrupt the signed payload (the first character), keeping the signature as it was.
    client.cookies.clear()  # a second cookie with another domain would be sent alongside it
    client.cookies.set("mm_session", ("A" if value[0] != "A" else "B") + value[1:])
    response = client.get("/settings", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_password_change_revokes_old_session(client: TestClient, app: FastAPI) -> None:
    set_password(client)
    session, repo = _settings(app)
    with session:
        repo.replace_password_hash(hash_password("new"))
        session.commit()
    response = client.get("/settings", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_logout_redirects_and_ends_session(client: TestClient) -> None:
    set_password(client)
    response = client.post("/logout", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    assert client.get("/settings", follow_redirects=False).headers["location"] == "/login"


def test_logout_without_session(client: TestClient) -> None:
    response = client.post("/logout", follow_redirects=False)
    assert response.status_code == 303


@pytest.mark.parametrize("path", GUARDED)
def test_guarded_redirects_to_login(client: TestClient, path: str) -> None:
    set_password(client)
    client.post("/logout")
    response = client.get(path, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_plan_creation_redirects_to_login_without_session(client: TestClient) -> None:
    set_password(client)
    client.post("/logout")
    response = client.post("/plans", data={"start": "2026-12-01"}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_htmx_request_gets_hx_redirect(client: TestClient) -> None:
    response = client.get("/settings", headers={"HX-Request": "true"}, follow_redirects=False)
    assert response.status_code == 204
    assert response.headers["hx-redirect"] == "/setup"
    set_password(client)
    client.post("/logout")
    response = client.get("/settings", headers={"HX-Request": "true"}, follow_redirects=False)
    assert response.status_code == 204
    assert response.headers["hx-redirect"] == "/login"


def test_every_non_public_route_is_guarded(app: FastAPI) -> None:
    unguarded = []
    for route in app.routes:
        if not isinstance(route, APIRoute) or route.path in PUBLIC_PATHS:
            continue

        def calls(dependant: object) -> set[object]:
            found: set[object] = set()
            for sub in getattr(dependant, "dependencies", []):
                found.add(sub.call)
                found |= calls(sub)
            return found

        if require_login not in calls(route.dependant):
            unguarded.append(route.path)
    assert unguarded == []


def test_public_assets_need_no_session(client: TestClient) -> None:
    assert client.get("/static/htmx.min.js").status_code == 200
    assert client.get("/healthz").status_code == 200


def test_logged_in_pages_and_nav(authed_client: TestClient) -> None:
    for path in ("/", "/settings"):
        response = authed_client.get(path)
        assert response.status_code == 200
        doc = Page(response.text)
        assert doc.has("nav-settings")
        assert doc.has("nav-logout")
    assert authed_client.get("/plans/1").status_code == 404


def test_setup_and_login_pages_have_no_nav(client: TestClient) -> None:
    assert not Page(client.get("/setup").text).has("nav")
    set_password(client)
    client.post("/logout")
    assert not Page(client.get("/login").text).has("nav")


def test_authed_client_is_logged_in(authed_client: TestClient) -> None:
    assert authed_client.get("/settings").status_code == 200


def test_cross_origin_post_refused(client: TestClient) -> None:
    set_password(client)
    response = client.post(
        "/login", data={"password": PASSWORD}, headers={"Origin": "http://evil.example"}
    )
    assert response.status_code == 403
    response = client.post(
        "/login", data={"password": PASSWORD}, headers={"Referer": "http://evil.example/x"}
    )
    assert response.status_code == 403


def test_same_origin_and_headerless_post_allowed(client: TestClient) -> None:
    set_password(client)
    response = client.post(
        "/login",
        data={"password": PASSWORD},
        headers={"Origin": "http://testserver"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert client.post("/login", data={"password": PASSWORD}).status_code == 200


def test_password_and_hash_never_logged(
    client: TestClient, app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    set_password(client)
    login(client, "a wrong password")
    login(client, PASSWORD)
    stored = _stored_hash(app)
    assert stored is not None
    text = caplog.text
    for record in caplog.records:
        text += str(record.getMessage())
    assert PASSWORD not in text
    assert "a wrong password" not in text
    assert stored not in text
