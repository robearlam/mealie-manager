"""Public routes: first-run setup, login and logout (F11)."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import RedirectResponse, Response
from pydantic import ValidationError

from mealie_manager.web.deps import AuthDep
from mealie_manager.web.forms import SetupForm, field_errors
from mealie_manager.web.messages import INCORRECT_PASSWORD
from mealie_manager.web.rendering import render

router = APIRouter()


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _start_session(request: Request, auth: AuthDep) -> None:
    request.session.clear()
    request.session["auth"] = True
    request.session["v"] = auth.password_version()


@router.get("/setup", response_model=None)
def setup_page(request: Request, auth: AuthDep) -> Response:
    if auth.is_configured():
        return _redirect("/login")
    return render(request, "pages/setup.html", errors={})


@router.post("/setup", response_model=None)
def setup_submit(
    request: Request,
    auth: AuthDep,
    password: Annotated[str, Form()] = "",
    password_confirm: Annotated[str, Form()] = "",
) -> Response:
    if auth.is_configured():
        return _redirect("/login")
    try:
        form = SetupForm(password=password, password_confirm=password_confirm)
    except ValidationError as exc:
        return render(request, "pages/setup.html", status_code=422, errors=field_errors(exc))
    if not auth.set_initial_password(form.password):
        return _redirect("/login")
    _start_session(request, auth)
    return _redirect("/")


@router.get("/login", response_model=None)
def login_page(request: Request, auth: AuthDep) -> Response:
    if not auth.is_configured():
        return _redirect("/setup")
    return render(request, "pages/login.html", error=None)


@router.post("/login", response_model=None)
def login_submit(
    request: Request, auth: AuthDep, password: Annotated[str, Form()] = ""
) -> Response:
    if not auth.is_configured():
        return _redirect("/setup")
    if not auth.verify(password):
        return render(request, "pages/login.html", error=INCORRECT_PASSWORD)
    _start_session(request, auth)
    return _redirect("/")


@router.post("/logout")
def logout(request: Request) -> RedirectResponse:
    request.session.clear()
    return _redirect("/login")
