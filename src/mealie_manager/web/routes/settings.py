"""Settings page, the Mealie connection actions (F01), LLM providers (F02) and planning settings
(F12).

Guarded by the app factory.
"""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from mealie_manager.clients.llm.registry import UnknownProviderError
from mealie_manager.domain.ingredients import parse_staples
from mealie_manager.domain.models import SiteRuleKind
from mealie_manager.messages import (
    ACTIVE_PROVIDER_CHANGED,
    ACTIVE_PROVIDER_LABEL,
    ACTIVE_PROVIDER_NONE,
    CONNECTION_SAVED,
    DENIED_URLS_CLEARED,
    DENIED_URLS_COUNT,
    DENIED_URLS_NONE,
    INVALID_DOMAIN,
    INVALID_SITE_RULE,
    NO_CONNECTION_SAVED,
    PLANNING_SAVED,
    PROVIDER_KEY_SAVED,
    PROVIDER_NOT_LINKED,
    PROVIDER_REMOVED,
    SITE_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.services.providers import ProviderResult, ProviderService, ProviderView
from mealie_manager.services.settings import (
    ConnectionResult,
    MealieSettingsService,
    MealieSettingsView,
    PlanningSettingsService,
)
from mealie_manager.services.site_rules import InvalidSiteRuleError, SiteRulesService
from mealie_manager.web.deps import (
    DeniedUrlsDep,
    MealieSettingsDep,
    PlanningSettingsDep,
    ProviderServiceDep,
    SiteRulesDep,
    set_denied_count,
)
from mealie_manager.web.forms import MealieForm, PlanningForm, field_errors
from mealie_manager.web.rendering import render

router = APIRouter(dependencies=[Depends(set_denied_count)])

PAGE = "pages/settings.html"
DENIED_PARTIAL = "partials/denied_urls.html"
MEALIE_PARTIAL = "partials/mealie_settings.html"
PLANNING_PARTIAL = "partials/planning_settings.html"
SITES_PARTIAL = "partials/site_settings.html"
PROVIDERS_PARTIAL = "partials/ai_providers.html"


def _initial_status(view: MealieSettingsView) -> str:
    if view.key_unreadable:
        return STORED_KEY_UNREADABLE
    return CONNECTION_SAVED if view.base_url else NO_CONNECTION_SAVED


def _provider_entry(
    view: ProviderView,
    *,
    acted: str | None,
    status: str | None,
    model: str | None,
    errors: dict[str, str] | None,
    status_state: str = "",
) -> dict[str, Any]:
    """One provider for the template; status, model and errors apply to the acted-on one."""
    if view.key_unreadable:
        initial = STORED_KEY_UNREADABLE
    else:
        initial = PROVIDER_KEY_SAVED if view.linked else PROVIDER_NOT_LINKED
    mine = acted == view.name
    entry = asdict(view)
    entry["status"] = status if mine and status is not None else initial
    entry["status_state"] = status_state if mine and status is not None else ""
    entry["errors"] = (errors or {}) if mine else {}
    if mine and model is not None:
        entry["model"] = model
    return entry


def _providers_context(
    providers: ProviderService,
    *,
    acted: str | None,
    status: str,
    provider_status: str | None,
    model: str | None,
    errors: dict[str, str] | None,
    general_errors: dict[str, str] | None,
    status_state: str = "",
) -> dict[str, Any]:
    views = providers.views()
    active = next((view.display_name for view in views if view.active), None)
    label = ACTIVE_PROVIDER_NONE if active is None else ACTIVE_PROVIDER_LABEL.format(name=active)
    return {
        "active_label": label,
        "status": status,
        "errors": general_errors or {},
        "entries": [
            _provider_entry(
                view,
                acted=acted,
                status=provider_status,
                model=model,
                errors=errors,
                status_state=status_state,
            )
            for view in views
        ],
    }


def _settings_context(
    service: MealieSettingsService,
    planning_service: PlanningSettingsService,
    sites: SiteRulesService,
    *,
    providers: ProviderService,
    status: str | None = None,
    base_url: str | None = None,
    errors: dict[str, str] | None = None,
    planning_status: str = "",
    planning_values: dict[str, str] | None = None,
    planning_errors: dict[str, str] | None = None,
    sites_status: str = "",
    sites_values: dict[str, str] | None = None,
    sites_errors: dict[str, str] | None = None,
    providers_status: str = "",
    providers_errors: dict[str, str] | None = None,
    provider_acted: str | None = None,
    provider_status: str | None = None,
    provider_model: str | None = None,
    provider_errors: dict[str, str] | None = None,
    status_state: str = "",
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
            "status_state": status_state if status is not None else "",
            "errors": errors or {},
        },
        "planning": {
            "fields": values,
            "status": planning_status,
            "errors": planning_errors or {},
        },
        "sites": {
            "entries": sites.list(),
            "fields": sites_values or {"domain": "", "rule": SiteRuleKind.ALLOW.value},
            "status": sites_status,
            "errors": sites_errors or {},
        },
        "providers": _providers_context(
            providers,
            acted=provider_acted,
            status=providers_status,
            provider_status=provider_status,
            model=provider_model,
            errors=provider_errors,
            general_errors=providers_errors,
            status_state=status_state,
        ),
    }


def _denied_context(request: Request, status: str = "") -> dict[str, Any]:
    """The denied-URLs section: the count recorded for this request, and a status."""
    count = int(getattr(request.state, "denied_count", 0))
    return {"count": count, "text": _denied_text(count), "status": status}


def _denied_text(count: int) -> str:
    if count == 0:
        return DENIED_URLS_NONE
    return DENIED_URLS_COUNT.format(count=count, noun=_noun(count))


def _noun(count: int) -> str:
    return "URL" if count == 1 else "URLs"


def _render_section(
    request: Request, status_code: int, partial: str, **context: Any
) -> HTMLResponse:
    """The partial for HTMX requests, the full page otherwise."""
    template = partial if request.headers.get("hx-request") == "true" else PAGE
    context.setdefault("denied", _denied_context(request))
    return render(request, template, status_code=status_code, **context)


@router.get("/settings")
def settings_page(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    context = _settings_context(service, planning, sites, providers=providers)
    return render(request, PAGE, denied=_denied_context(request), **context)


@router.post("/settings/denied-urls/clear")
def clear_denied_urls(
    request: Request,
    denied: DeniedUrlsDep,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Forget every denied URL so each can be suggested again (F07)."""
    removed = denied.clear()
    request.state.denied_count = 0
    status = (
        DENIED_URLS_NONE
        if removed == 0
        else DENIED_URLS_CLEARED.format(count=removed, noun=_noun(removed))
    )
    context = _settings_context(service, planning, sites, providers=providers)
    context["denied"] = _denied_context(request, status=status)
    return _render_section(request, 200, DENIED_PARTIAL, **context)


def _handle(
    request: Request,
    service: MealieSettingsService,
    planning: PlanningSettingsService,
    sites: SiteRulesService,
    providers: ProviderService,
    base_url: str,
    api_key: str,
    *,
    save: bool,
) -> HTMLResponse:
    try:
        form = MealieForm(base_url=base_url, api_key=api_key)
    except ValidationError as exc:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            base_url=base_url.strip(),
            errors=field_errors(exc),
        )
        return _render_section(request, 422, MEALIE_PARTIAL, **context)
    result: ConnectionResult = (
        service.save(form.base_url, form.api_key)
        if save
        else service.test(form.base_url, form.api_key)
    )
    if result.key_missing:
        errors = {"api_key": result.message}
        context = _settings_context(
            service, planning, sites, providers=providers, base_url=form.base_url, errors=errors
        )
        return _render_section(request, 422, MEALIE_PARTIAL, **context)
    shown_url = None if result.saved else form.base_url
    context = _settings_context(
        service,
        planning,
        sites,
        providers=providers,
        status=result.message,
        status_state="success" if result.ok else "error",
        base_url=shown_url,
    )
    return _render_section(request, 200, MEALIE_PARTIAL, **context)


@router.post("/settings/mealie/test")
def check_mealie_connection(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, planning, sites, providers, base_url, api_key, save=False)


@router.post("/settings/mealie")
def save_mealie(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    base_url: Annotated[str, Form()] = "",
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    return _handle(request, service, planning, sites, providers, base_url, api_key, save=True)


@router.post("/settings/planning")
def save_planning(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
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
            service,
            planning,
            sites,
            providers=providers,
            planning_values=submitted,
            planning_errors=field_errors(exc),
        )
        return _render_section(request, 422, PLANNING_PARTIAL, **context)
    planning.save(form.no_repeat_days, form.suggestion_count, parse_staples(form.staples))
    context = _settings_context(
        service, planning, sites, providers=providers, planning_status=PLANNING_SAVED
    )
    return _render_section(request, 200, PLANNING_PARTIAL, **context)


@router.post("/settings/sites")
def add_site(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    domain: Annotated[str, Form()] = "",
    rule: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Put a domain on the allow or deny list (F08)."""
    try:
        sites.add(domain, rule)
    except InvalidSiteRuleError as exc:
        message = INVALID_DOMAIN if exc.field == "domain" else INVALID_SITE_RULE
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            sites_values={"domain": domain.strip(), "rule": rule},
            sites_errors={exc.field: message},
        )
        return _render_section(request, 422, SITES_PARTIAL, **context)
    context = _settings_context(
        service, planning, sites, providers=providers, sites_status=SITE_SAVED
    )
    return _render_section(request, 200, SITES_PARTIAL, **context)


@router.post("/settings/sites/{domain}/delete")
def remove_site(
    request: Request,
    domain: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Take a domain off its list; unknown domains change nothing (F08)."""
    sites.remove(domain)
    context = _settings_context(
        service, planning, sites, providers=providers, sites_status=SITE_SAVED
    )
    return _render_section(request, 200, SITES_PARTIAL, **context)


def _provider_response(
    request: Request,
    service: MealieSettingsService,
    planning: PlanningSettingsService,
    sites: SiteRulesService,
    providers: ProviderService,
    *,
    provider: str,
    model: str,
    result: ProviderResult,
) -> HTMLResponse:
    """Render the providers section after a save or test of one provider."""
    if result.key_missing:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            provider_acted=provider,
            provider_model=model.strip(),
            provider_errors={"api_key": result.message},
        )
        return _render_section(request, 422, PROVIDERS_PARTIAL, **context)
    context = _settings_context(
        service,
        planning,
        sites,
        providers=providers,
        provider_acted=provider,
        provider_status=result.message,
        status_state="success" if result.ok else "error",
        provider_model=None if result.saved else model.strip() or None,
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


@router.post("/settings/providers/active")
def set_active_provider(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    provider: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Choose which linked provider web discovery uses (F02)."""
    try:
        result = providers.set_active(provider)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    if not result.ok:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            providers_errors={"provider": result.message},
        )
        return _render_section(request, 422, PROVIDERS_PARTIAL, **context)
    context = _settings_context(
        service, planning, sites, providers=providers, providers_status=ACTIVE_PROVIDER_CHANGED
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


@router.post("/settings/providers/{provider}/test")
def check_provider_key(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    api_key: Annotated[str, Form()] = "",
    model: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Check a typed or stored key; writes nothing (F02)."""
    try:
        result = providers.test(provider, api_key, model)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    return _provider_response(
        request, service, planning, sites, providers, provider=provider, model=model, result=result
    )


@router.post("/settings/providers/{provider}/delete")
def delete_provider(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Unlink a provider; one that is not linked changes nothing (F02)."""
    try:
        providers.delete(provider)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    context = _settings_context(
        service, planning, sites, providers=providers, providers_status=PROVIDER_REMOVED
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


@router.post("/settings/providers/{provider}")
def save_provider(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    api_key: Annotated[str, Form()] = "",
    model: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Store a provider's key and model without checking them (F02)."""
    try:
        result = providers.save(provider, api_key, model)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    return _provider_response(
        request, service, planning, sites, providers, provider=provider, model=model, result=result
    )
