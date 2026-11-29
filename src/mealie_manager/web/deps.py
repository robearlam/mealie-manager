"""FastAPI dependency providers that read from ``app.state``."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from jinja2 import Environment
from sqlalchemy.orm import Session

from mealie_manager.clock import Clock
from mealie_manager.services.auth import AuthService
from mealie_manager.services.settings import MealieSettingsService


def get_db(request: Request) -> Iterator[Session]:
    """Yield one session per request."""
    with request.app.state.session_factory() as session:
        yield session


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_templates(request: Request) -> Environment:
    templates: Environment = request.app.state.templates
    return templates


def get_auth_service(db: Annotated[Session, Depends(get_db)]) -> AuthService:
    return AuthService(db)


AuthDep = Annotated[AuthService, Depends(get_auth_service)]


def get_mealie_settings_service(
    db: Annotated[Session, Depends(get_db)], request: Request
) -> MealieSettingsService:
    return MealieSettingsService(
        db, request.app.state.settings.secret_key, request.app.state.mealie_transport
    )


MealieSettingsDep = Annotated[MealieSettingsService, Depends(get_mealie_settings_service)]


class LoginRedirect(Exception):  # noqa: N818 - a control-flow signal, not an error
    """Raised by ``require_login``; the app turns it into a redirect."""

    def __init__(self, location: str) -> None:
        super().__init__(location)
        self.location = location


def require_login(request: Request, auth: AuthDep) -> None:
    """Guard: send to /setup before a password exists, to /login without a session."""
    if not auth.is_configured():
        raise LoginRedirect("/setup")
    if not auth.session_is_valid(request.session):
        raise LoginRedirect("/login")
