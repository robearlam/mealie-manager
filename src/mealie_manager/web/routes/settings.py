"""Settings page, the Mealie connection actions (F01) and planning settings (F12).

Guarded by the app factory.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from mealie_manager.domain.ingredients import parse_staples
from mealie_manager.services.settings import (
    ConnectionResult,
    MealieSettingsService,
    MealieSettingsView,
    PlanningSettingsService,
)
from mealie_manager.web.deps import MealieSettingsDep, PlanningSettingsDep
from mealie_manager.web.forms import MealieForm, PlanningForm, field_errors
from mealie_manager.web.messages import (
    CONNECTION_SAVED,
    NO_CONNECTION_SAVED,
    PLANNING_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.web.rendering import render

router = APIRouter()

PAGE = "pages/settings.html"
MEALIE_PARTIAL = "partials/mealie_settings.html"
PLANNING_PARTIAL = "partials/planning_settings.html"


def _initial_status(view: MealieSettingsView) -> str:
    if view.key_unreadable:
        return STORED_KEY_UNREADABLE
    return CONNECTION_SAVED if view.base_url else NO_CONNECTION_SAVED


def _settings_context(
    service: MealieSettingsService,
    planning_service: PlanningSettingsService,
    *,
    status: str | None = None,
    base_url: str | None = None,
    errors: dict[str, str] | None = None,
    planning_status: str = "",
    planning_values: dict[str, str] | None = None,
    planning_errors: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Context for the settings page; later tasks add their sections here."""
    view = service.view()
    stored = planning_service.view()
    values = planning_values or {
        "no_repeat_days": str(stored.no_repeat_days),
        "suggestion_count": str(stored.suggestion_count),
        "staples": "\n".join(stored.staples),
    }
    return {
        "mealie": {
            "base_url": view.base_url if base_url is None else base_url,
            "masked_key": view.masked_key,
            "status": status if status is not None else _initial_status(view),
            "errors": errors or {},
        },
        "planning": {
            "fields": values,
            "status": planning_status,
            "errors": planning_errors or {},
        },
    }


def _render_section(
    request: Request, status_code: int, partial: str, **context: Any
) -> HTMLResponse:
    """The partial for HTMX requests, the full page otherwise."""
    template = partial if request.headers.get("hx-request") == "true" else PAGE
    return render(request, template, status_code=status_code, **context)


@router.get("/settings")
def settings_page(
    request: Request, service: MealieSettingsDep, planning: PlanningSettingsDep
) -> HTMLResponse:
    return render(request, PAGE, **_settings_context(service, planning))


def _handle(
    request: Request,
    service: MealieSettingsService,
    planning: PlanningSettingsService,
    base_url: str,
    api_key: str,
    *,
    save: bool,
) -> HTMLResponse:
    try:
        form = MealieForm(base_url=base_url, api_key=api_key)
    except ValidationError as exc:
        context = _settings_context(
            service, planning, base_url=base_url.strip(), errors=field_errors(exc)
        )
        return _render_section(request, 422, MEALIE_PARTIAL, **context)
    result: ConnectionResult = (
        service.save(form.base_url, form.api_key)
        if save
        else service.test(form.base_url, form.api_key)
    )
    if result.key_missing:
        errors = {"api_key": result.message}
        context = _settings_context(service, planning, base_url=form.base_url, errors=errors)
        return _render_section(request, 422, MEALIE_PARTIAL, **context)
    shown_url = None if result.saved else form.base_url
    context = _settings_context(service, planning, status=result.message, base_url=shown_url)
    return _render_section(request, 200, MEALIE_PARTIAL, **context)


@router.post("/settings/mealie/test")
def check_mealie_connection(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, planning, base_url, api_key, save=False)


@router.post("/settings/mealie")
def save_mealie(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, planning, base_url, api_key, save=True)


@router.post("/settings/planning")
def save_planning(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    no_repeat_days: Annotated[str, Form()] = "",
    suggestion_count: Annotated[str, Form()] = "",
    staples: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Validate and store the planning settings (F12)."""
    try:
        form = PlanningForm(
            no_repeat_days=no_repeat_days, suggestion_count=suggestion_count, staples=staples
        )
    except ValidationError as exc:
        submitted = {
            "no_repeat_days": no_repeat_days.strip(),
            "suggestion_count": suggestion_count.strip(),
            "staples": staples,
        }
        context = _settings_context(
            service, planning, planning_values=submitted, planning_errors=field_errors(exc)
        )
        return _render_section(request, 422, PLANNING_PARTIAL, **context)
    planning.save(form.no_repeat_days, form.suggestion_count, parse_staples(form.staples))
    context = _settings_context(service, planning, planning_status=PLANNING_SAVED)
    return _render_section(request, 200, PLANNING_PARTIAL, **context)
