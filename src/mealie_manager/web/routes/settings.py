"""Settings page, the Mealie connection actions (F01), LLM providers (F02) and planning settings
(F12).

Guarded by the app factory.
"""

from dataclasses import asdict
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import ValidationError

from mealie_manager.clients.llm.base import LlmError
from mealie_manager.clients.llm.registry import PROVIDERS, UnknownProviderError, provider_spec
from mealie_manager.domain.ingredients import parse_staples
from mealie_manager.domain.modelchoice import ModelChoices
from mealie_manager.domain.models import SiteRuleKind
from mealie_manager.messages import (
    CONNECTION_SAVED,
    DENIED_URLS_CLEARED,
    DENIED_URLS_COUNT,
    DENIED_URLS_NONE,
    ENTER_MEALIE_URL,
    INVALID_DOMAIN,
    INVALID_SITE_RULE,
    MEALIE_REMOVED,
    MODEL_NOT_LISTED,
    NO_CONNECTION_SAVED,
    PLANNING_SAVED,
    PROVIDER_KEY_ACCEPTED,
    PROVIDER_KEY_SAVED,
    PROVIDER_REMOVED,
    REMOVE_MEALIE_PROMPT,
    REMOVE_PROVIDER_PROMPT,
    SITE_SAVED,
    STORED_KEY_UNREADABLE,
)
from mealie_manager.services.providers import (
    ApiKeyMissingError,
    ProviderResult,
    ProviderService,
    ProviderView,
)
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
MEALIE_STATUS_PARTIAL = "partials/mealie_status.html"
PROVIDER_STATUS_PARTIAL = "partials/provider_status.html"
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
    choices: ModelChoices | None,
    errors: dict[str, str] | None,
    status_state: str = "",
) -> dict[str, Any]:
    """One provider for the template; status, choices and errors apply to the acted-on one."""
    if view.key_unreadable:
        initial = STORED_KEY_UNREADABLE
    else:
        initial = PROVIDER_KEY_SAVED if view.linked else ""
    mine = acted == view.name
    entry = asdict(view)
    entry["status"] = status if mine and status is not None else initial
    entry["status_state"] = status_state if mine and status is not None else ""
    entry["errors"] = (errors or {}) if mine else {}
    entry["model"] = view.chosen_model
    shown = choices if mine else None
    entry["options"] = [] if shown is None else _model_options(shown)
    entry["save_enabled"] = shown is not None
    return entry


def _model_options(choices: ModelChoices) -> list[dict[str, Any]]:
    """The Model dropdown: bare id as value, "(recommended)" on the family pick (ADR-014)."""
    return [
        {
            "id": model.id,
            "label": f"{model.id} (recommended)" if model.id == choices.recommended else model.id,
            "selected": model.id == choices.selected,
        }
        for model in choices.models
    ]


def _providers_context(
    providers: ProviderService,
    *,
    acted: str | None,
    status: str,
    provider_status: str | None,
    choices: ModelChoices | None,
    errors: dict[str, str] | None,
    general_errors: dict[str, str] | None,
    status_state: str = "",
    selected: str | None = None,
    confirm_remove: bool = False,
) -> dict[str, Any]:
    """The AI section: the card of the linked provider, or the add form (one provider at a time)."""
    views = providers.views()
    by_name = {view.name: view for view in views}
    linked = next((view for view in views if view.linked), None)
    card = linked if linked is not None and not linked.key_unreadable else None
    if acted in by_name:
        chosen = str(acted)
    elif selected in by_name:
        chosen = str(selected)
    else:
        chosen = linked.name if linked is not None else views[0].name
    shown = card if card is not None else by_name[chosen]
    entry = _provider_entry(
        shown,
        acted=acted,
        status=provider_status,
        choices=choices,
        errors=errors,
        status_state=status_state,
    )
    return {
        "status": status,
        "errors": general_errors or {},
        "card": card is not None,
        "confirm_remove": confirm_remove and card is not None,
        "remove_prompt": REMOVE_PROVIDER_PROMPT.format(name=shown.display_name),
        "entry": entry,
        "selected": chosen,
        "options": [
            {"name": spec.name, "display_name": spec.display_name} for spec in PROVIDERS.values()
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
    provider_choices: ModelChoices | None = None,
    provider_errors: dict[str, str] | None = None,
    status_state: str = "",
    confirm_mealie_remove: bool = False,
    confirm_provider_remove: bool = False,
    selected_provider: str | None = None,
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
            "saved": bool(view.base_url and view.masked_key),
            "confirm_remove": confirm_mealie_remove,
            "remove_prompt": REMOVE_MEALIE_PROMPT,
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
            choices=provider_choices,
            errors=provider_errors,
            general_errors=providers_errors,
            status_state=status_state,
            selected=selected_provider,
            confirm_remove=confirm_provider_remove,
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


def _is_htmx(request: Request) -> bool:
    return request.headers.get("hx-request") == "true"


def _mealie_status(request: Request, message: str, state: str, status_code: int) -> HTMLResponse:
    """Only the Mealie status line, so an HTMX Test leaves the typed fields alone (C1)."""
    mealie = {"status": message, "status_state": state}
    return render(request, MEALIE_STATUS_PARTIAL, status_code=status_code, mealie=mealie)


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
    wrapper_only = not save and _is_htmx(request)
    try:
        form = MealieForm(base_url=base_url, api_key=api_key)
    except ValidationError as exc:
        if wrapper_only:
            message = next(iter(field_errors(exc).values()), ENTER_MEALIE_URL)
            return _mealie_status(request, message, "error", 422)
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
        if wrapper_only:
            return _mealie_status(request, result.message, "error", 422)
        errors = {"api_key": result.message}
        context = _settings_context(
            service, planning, sites, providers=providers, base_url=form.base_url, errors=errors
        )
        return _render_section(request, 422, MEALIE_PARTIAL, **context)
    if wrapper_only:
        return _mealie_status(request, result.message, "success" if result.ok else "error", 200)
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
    """Test the typed connection, or the saved one when nothing was typed (F01, C2)."""
    if not base_url.strip() and not api_key.strip():
        base_url = service.view().base_url or base_url
    return _handle(request, service, planning, sites, providers, base_url, api_key, save=False)


@router.get("/settings/mealie")
def show_mealie(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """The Mealie section: the card, or the form when nothing is saved (C2)."""
    context = _settings_context(service, planning, sites, providers=providers)
    return _render_section(request, 200, MEALIE_PARTIAL, **context)


@router.get("/settings/mealie/remove")
def ask_remove_mealie(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Ask before removing the connection; writes nothing (C2)."""
    context = _settings_context(
        service, planning, sites, providers=providers, confirm_mealie_remove=True
    )
    return _render_section(request, 200, MEALIE_PARTIAL, **context)


@router.post("/settings/mealie/delete")
def delete_mealie(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Forget the saved URL and key; plans and suggestions stay (C2)."""
    service.delete()
    context = _settings_context(
        service,
        planning,
        sites,
        providers=providers,
        status=MEALIE_REMOVED,
        status_state="success",
    )
    return _render_section(request, 200, MEALIE_PARTIAL, **context)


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
    result: ProviderResult,
    wrapper_only: bool = False,
) -> HTMLResponse:
    """Render the providers section after a save or check of one provider.

    ``wrapper_only`` answers an HTMX Check key with just the result wrapper, so typed values
    stay and the key is never echoed (C1).
    """
    if wrapper_only:
        view = next(view for view in providers.views() if view.name == provider)
        entry = _provider_entry(
            view,
            acted=provider,
            status=result.message,
            choices=result.choices,
            errors=None,
            status_state="success" if result.ok else "error",
        )
        status_code = 422 if result.key_missing else 200
        return render(request, PROVIDER_STATUS_PARTIAL, status_code=status_code, entry=entry)
    if result.refused:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            providers_errors={"provider": result.message},
        )
        return _render_section(request, 422, PROVIDERS_PARTIAL, **context)
    if result.key_missing:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            provider_acted=provider,
            provider_errors={"api_key": result.message},
        )
        return _render_section(request, 422, PROVIDERS_PARTIAL, **context)
    if result.model_invalid:
        context = _settings_context(
            service,
            planning,
            sites,
            providers=providers,
            provider_acted=provider,
            provider_status=PROVIDER_KEY_ACCEPTED,
            status_state="success",
            provider_choices=result.choices,
            provider_errors={"model": MODEL_NOT_LISTED},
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
        provider_choices=None if result.saved else result.choices,
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


def _check(providers: ProviderService, provider: str, api_key: str) -> ProviderResult:
    """Run Check key and turn the outcome into a result; an unknown provider raises."""
    try:
        found = providers.check_key(provider, api_key)
    except UnknownProviderError:
        raise
    except ApiKeyMissingError as exc:
        return ProviderResult(False, exc.user_message, key_missing=True)
    except LlmError as exc:
        return ProviderResult(False, exc.user_message)
    return ProviderResult(True, PROVIDER_KEY_ACCEPTED, choices=found)


@router.post("/settings/providers/{provider}/test")
def check_provider_key(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    api_key: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Check a typed or stored key and list its chat models; writes nothing (F02, ADR-014)."""
    try:
        result = _check(providers, provider, api_key)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    return _provider_response(
        request,
        service,
        planning,
        sites,
        providers,
        provider=provider,
        result=result,
        wrapper_only=_is_htmx(request),
    )


@router.get("/settings/providers")
def show_providers(
    request: Request,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    provider: str | None = None,
) -> HTMLResponse:
    """The AI section: the card, or the add form with ``?provider=`` preselected (C3)."""
    context = _settings_context(
        service, planning, sites, providers=providers, selected_provider=provider
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


@router.get("/settings/providers/{provider}/remove")
def ask_remove_provider(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Ask before unlinking the provider; writes nothing (C3)."""
    try:
        provider_spec(provider)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    linked = providers.linked_name() == provider
    context = _settings_context(
        service,
        planning,
        sites,
        providers=providers,
        confirm_provider_remove=linked,
        selected_provider=provider,
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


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


@router.get("/settings/providers/{provider}/model")
def open_model_picker(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
) -> HTMLResponse:
    """Fetch the stored key's list and open the model dropdown on the card; writes nothing (C2)."""
    try:
        provider_spec(provider)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    found: ModelChoices | None = None
    message: str | None = None
    if providers.linked_name() == provider:
        try:
            found = providers.choices_for_stored(provider)
        except LlmError as exc:
            message = exc.user_message
    context = _settings_context(
        service,
        planning,
        sites,
        providers=providers,
        provider_acted=provider if message is not None or found is not None else None,
        provider_status=message,
        status_state="error" if message is not None else "",
        provider_choices=found,
    )
    return _render_section(request, 200, PROVIDERS_PARTIAL, **context)


@router.post("/settings/providers/{provider}/model")
def save_model(
    request: Request,
    provider: str,
    service: MealieSettingsDep,
    planning: PlanningSettingsDep,
    sites: SiteRulesDep,
    providers: ProviderServiceDep,
    model: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Store a new model for the linked provider, leaving its key alone (C2, ADR-014)."""
    try:
        result = providers.change_model(provider, model)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    return _provider_response(
        request, service, planning, sites, providers, provider=provider, result=result
    )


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
    """Check the key, then link the provider with the chosen model, if any (F02, F20)."""
    try:
        result = providers.link(provider, api_key, model)
    except UnknownProviderError:
        raise HTTPException(status_code=404) from None
    return _provider_response(
        request, service, planning, sites, providers, provider=provider, result=result
    )
