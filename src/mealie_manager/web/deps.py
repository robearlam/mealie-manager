"""FastAPI dependency providers that read from ``app.state``."""

from collections.abc import Iterator

from fastapi import Request
from jinja2 import Environment
from sqlalchemy.orm import Session

from mealie_manager.clock import Clock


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
