"""Template rendering helper."""

from typing import Any

from fastapi import Request
from fastapi.responses import HTMLResponse


def render(request: Request, template: str, status_code: int = 200, **context: Any) -> HTMLResponse:
    """Render a template from ``app.state.templates``."""
    html = request.app.state.templates.get_template(template).render(request=request, **context)
    return HTMLResponse(html, status_code=status_code)
