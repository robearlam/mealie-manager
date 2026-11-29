"""Application factory."""

from dataclasses import dataclass
from pathlib import Path

import httpx
from fastapi import APIRouter, FastAPI
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape

from mealie_manager.clock import Clock, SystemClock
from mealie_manager.config import Settings, load_settings
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.web.routes import health

WEB_DIR = Path(__file__).resolve().parent / "web"
DB_FILENAME = "mealie-manager.db"

ROUTERS: list[APIRouter] = [health.router]


@dataclass(frozen=True)
class Overrides:
    """Test seams: replace collaborators the app would otherwise build itself."""

    clock: Clock | None = None
    mealie_transport: httpx.BaseTransport | None = None


def create_app(settings: Settings | None = None, overrides: Overrides | None = None) -> FastAPI:
    """Build the FastAPI application, migrating the database first."""
    settings = settings if settings is not None else load_settings()
    overrides = overrides if overrides is not None else Overrides()

    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db_path = settings.data_dir / DB_FILENAME
    run_migrations(db_path)

    engine = make_engine(db_path)
    app = FastAPI(title="Mealie Manager")
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = make_session_factory(engine)
    app.state.clock = overrides.clock if overrides.clock is not None else SystemClock()
    app.state.mealie_transport = overrides.mealie_transport
    app.state.templates = Environment(
        loader=FileSystemLoader(WEB_DIR / "templates"),
        autoescape=select_autoescape(["html"]),
    )

    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    for router in ROUTERS:
        app.include_router(router)
    return app
