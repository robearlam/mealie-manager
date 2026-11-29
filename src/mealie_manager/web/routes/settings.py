"""Settings page and the Mealie connection actions (F01). Guarded by the app factory."""

from typing import Annotated, Any

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from mealie_manager.services.settings import (
    ConnectionResult,
    MealieSettingsService,
    MealieSettingsView,
)
from mealie_manager.web.deps import MealieSettingsDep
from mealie_manager.web.forms import MealieForm, field_errors
from mealie_manager.web.messages import (
    CONNECTION_SAVED,
    NO_CONNECTION_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.web.rendering import render

router = APIRouter()

PAGE = "pages/settings.html"
MEALIE_PARTIAL = "partials/mealie_settings.html"


def _initial_status(view: MealieSettingsView) -> str:
    if view.key_unreadable:
        return STORED_KEY_UNREADABLE
    return CONNECTION_SAVED if view.base_url else NO_CONNECTION_SAVED


def _settings_context(
    service: MealieSettingsService,
    *,
    status: str | None = None,
    base_url: str | None = None,
    errors: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Context for the settings page; later tasks add their sections here."""
    view = service.view()
    return {
        "mealie": {
            "base_url": view.base_url if base_url is None else base_url,
            "masked_key": view.masked_key,
            "status": status if status is not None else _initial_status(view),
            "errors": errors or {},
        }
    }


def _render_section(request: Request, status_code: int, **context: Any) -> HTMLResponse:
    """The partial for HTMX requests, the full page otherwise."""
    template = MEALIE_PARTIAL if request.headers.get("hx-request") == "true" else PAGE
    return render(request, template, status_code=status_code, **context)


@router.get("/settings")
def settings_page(request: Request, service: MealieSettingsDep) -> HTMLResponse:
    return render(request, PAGE, **_settings_context(service))


def _handle(
    request: Request,
    service: MealieSettingsService,
    base_url: str,
    api_key: str,
    *,
    save: bool,
) -> HTMLResponse:
    try:
        form = MealieForm(base_url=base_url, api_key=api_key)
    except ValidationError as exc:
        context = _settings_context(service, base_url=base_url.strip(), errors=field_errors(exc))
        return _render_section(request, 422, **context)
    result: ConnectionResult = (
        service.save(form.base_url, form.api_key)
        if save
        else service.test(form.base_url, form.api_key)
    )
    if result.key_missing:
        errors = {"api_key": result.message}
        context = _settings_context(service, base_url=form.base_url, errors=errors)
        return _render_section(request, 422, **context)
    shown_url = None if result.saved else form.base_url
    context = _settings_context(service, status=result.message, base_url=shown_url)
    return _render_section(request, 200, **context)


@router.post("/settings/mealie/test")
def check_mealie_connection(
    request: Request,
    service: MealieSettingsDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, base_url, api_key, save=False)


@router.post("/settings/mealie")
def save_mealie(
    request: Request,
    service: MealieSettingsDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, base_url, api_key, save=True)
