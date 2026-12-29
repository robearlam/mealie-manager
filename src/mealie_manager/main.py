"""Application factory."""

from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape
from starlette.middleware.sessions import SessionMiddleware

from mealie_manager.clients.llm.registry import (
    create_classifier,
    create_describer,
    create_finder,
)
from mealie_manager.clock import Clock, SystemClock
from mealie_manager.config import Settings, load_settings
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.security import session_secret
from mealie_manager.services.plan_run import PlanRunRegistry, RunLauncher, launch_in_thread
from mealie_manager.services.providers import ClassifierFactory, DescriberFactory, FinderFactory
from mealie_manager.services.save_guard import SaveGuard
from mealie_manager.version import get_version
from mealie_manager.web.csrf import csrf_middleware
from mealie_manager.web.deps import LoginRedirect, require_login
from mealie_manager.web.routes import auth, health, pages, runs
from mealie_manager.web.routes import settings as settings_routes

WEB_DIR = Path(__file__).resolve().parent / "web"
DB_FILENAME = "mealie-manager.db"
SESSION_MAX_AGE = 30 * 24 * 3600

# Public routers need no session. Every other router goes in GUARDED_ROUTERS, which are
# included with ``require_login`` so a new router is guarded by default.
PUBLIC_ROUTERS: list[APIRouter] = [health.router, auth.router]
GUARDED_ROUTERS: list[APIRouter] = [pages.router, runs.router, settings_routes.router]


def _login_redirect(request: Request, exc: Exception) -> Response:
    if not isinstance(exc, LoginRedirect):
        raise exc
    if request.headers.get("hx-request") == "true":
        return Response(status_code=204, headers={"HX-Redirect": exc.location})
    return Response(status_code=303, headers={"Location": exc.location})


@dataclass(frozen=True)
class Overrides:
    """Test seams: replace collaborators the app would otherwise build itself."""

    clock: Clock | None = None
    mealie_transport: httpx.BaseTransport | None = None
    finder_factory: FinderFactory | None = None
    classifier_factory: ClassifierFactory | None = None
    describer_factory: DescriberFactory | None = None
    run_launcher: RunLauncher | None = None
    app_version: str | None = None


def create_app(settings: Settings | None = None, overrides: Overrides | None = None) -> FastAPI:
    """Build the FastAPI application, migrating the database first."""
    settings = settings if settings is not None else load_settings()
    overrides = overrides if overrides is not None else Overrides()

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db_path = settings.data_dir / DB_FILENAME
    run_migrations(db_path)

    engine = make_engine(db_path)
    app = FastAPI(title="Mealie Manager")
    app_version = overrides.app_version if overrides.app_version is not None else get_version()
    app.state.app_version = app_version
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.clock = overrides.clock if overrides.clock is not None else SystemClock()
    app.state.mealie_transport = overrides.mealie_transport
    app.state.finder_factory = (
        overrides.finder_factory if overrides.finder_factory is not None else create_finder
    )
    app.state.classifier_factory = (
        overrides.classifier_factory
        if overrides.classifier_factory is not None
        else create_classifier
    )
    app.state.describer_factory = (
        overrides.describer_factory if overrides.describer_factory is not None else create_describer
    )
    app.state.save_guard = SaveGuard()
    app.state.runs = PlanRunRegistry()
    app.state.run_launcher = (
        overrides.run_launcher if overrides.run_launcher is not None else launch_in_thread
    )
    app.state.templates = Environment(
        loader=FileSystemLoader(WEB_DIR / "templates"),
        autoescape=select_autoescape(["html"]),
    )
    # A global, not a context processor: tests render base.html bare (ADR-027).
    app.state.templates.globals["app_version"] = app_version

    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    app.add_exception_handler(LoginRedirect, _login_redirect)
    for router in PUBLIC_ROUTERS:
        app.include_router(router)
    for router in GUARDED_ROUTERS:
        app.include_router(router, dependencies=[Depends(require_login)])

    # Last added is outermost: the session must wrap everything else.
    app.middleware("http")(csrf_middleware)
    app.add_middleware(
        SessionMiddleware,
        secret_key=session_secret(settings.secret_key),
        session_cookie="mm_session",
        max_age=SESSION_MAX_AGE,
        same_site="strict",
        https_only=False,
    )
    return app
