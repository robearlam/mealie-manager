"""Plan form (``/``), plan creation and the plan page (F03). Guarded by the app factory."""

import datetime as dt
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError

from mealie_manager.clients.mealie import MealieError
from mealie_manager.domain.models import MEAL_ORDER, LeftoverMode, Meal, PlanStatus
from mealie_manager.messages import (
    AI_DISABLED_NOTICE,
    ALREADY_SAVED_WARNING,
    CLASSIFY_FAILED,
    CLASSIFY_INGREDIENTS_FAILED,
    COST_HINT,
    COUNTED_MEALS,
    DESCRIBE_FAILED,
    DESCRIBE_FILLED,
    DESCRIBE_HINT,
    DESCRIBE_LEFT_OUT,
    DISCOVERY_NOTHING_NEW,
    MEALIE_NOT_CONNECTED,
    MODEL_NOTICE,
    NO_RECIPE_SLOT,
    NO_SWAP_OPTIONS,
    PREFERENCE_LABELS,
    SAVE_IN_PROGRESS,
    SAVE_LIST_CREATED,
    SAVE_LIST_FAILED,
    SAVE_NOTHING_NEW,
    SAVE_NOTHING_TO_DO,
    SAVE_REMOVED,
    SAVE_RESULT_FAILED,
    SAVE_RESULT_SAVED,
    SAVE_SUMMARY,
    SAVE_SUMMARY_FAILED,
    SWAP_NOT_ALLOWED,
)
from mealie_manager.services.describe import describe_plan
from mealie_manager.services.plan_editing import SlotOptions, SwapResult
from mealie_manager.services.plan_run import (
    RunKind,
    create_work,
    regenerate_work,
    run_create,
    run_regenerate,
)
from mealie_manager.services.planning import PlanService, PlanView
from mealie_manager.services.save import SaveOutcome
from mealie_manager.web.deps import (
    PlanEditServiceDep,
    PlanServiceDep,
    ProviderServiceDep,
    SaveGuardDep,
    SaveServiceDep,
    SuggestionServiceDep,
    get_clock,
    set_ai_enabled,
)
from mealie_manager.web.forms import (
    DAYS_RANGE_BOUNDS,
    MAX_SEED,
    PEOPLE_RANGE_BOUNDS,
    PlanForm,
    apply_description,
    field_errors,
    parse_ascii_int,
)
from mealie_manager.web.rendering import render
from mealie_manager.web.routes.runs import run_registry, start_run

router = APIRouter(dependencies=[Depends(set_ai_enabled)])

PAGE = "pages/plan_new.html"
FORM_PARTIAL = "partials/plan_form.html"
DEFAULT_DAYS = 7
DEFAULT_PEOPLE = 2
MAX_DESCRIPTION = 500


def _known_meals(raw: list[str]) -> list[str]:
    """Known meal values, de-duplicated, in breakfast, lunch, dinner order."""
    return [meal.value for meal in MEAL_ORDER if meal.value in raw]


def _in_range(raw: str | None, bounds: tuple[int, int], default: int) -> int:
    number = parse_ascii_int(raw or "")
    if number is None:
        return default
    return number if bounds[0] <= number <= bounds[1] else default


def _form_values(
    request: Request,
    start: str | None,
    days: str | None,
    people: str | None,
    meals: list[str],
    leftovers: str | None,
) -> dict[str, Any]:
    """Form values for ``GET /``: bad or missing input falls back to defaults."""
    tomorrow = get_clock(request).today() + dt.timedelta(days=1)
    try:
        start_date = dt.date.fromisoformat((start or "").strip())
    except ValueError:
        start_date = tomorrow
    sent = request.query_params
    chosen = _known_meals(meals)
    if "meals" not in sent and "start" not in sent:
        chosen = [Meal.DINNER.value]
    mode = leftovers if leftovers in set(LeftoverMode) else LeftoverMode.NONE.value
    if mode == LeftoverMode.NEXT_DAY_LUNCH and Meal.LUNCH not in chosen:
        mode = LeftoverMode.NONE.value
    return {
        "start": start_date.isoformat(),
        "days": _in_range(days, DAYS_RANGE_BOUNDS, DEFAULT_DAYS),
        "people": _in_range(people, PEOPLE_RANGE_BOUNDS, DEFAULT_PEOPLE),
        "meals": chosen,
        "leftovers": mode,
        "seed": "",
        "preferences": sent.getlist("preferences"),
        # Ticked on a fresh form; once the form has been sent, what it sent.
        "reuse_existing": "start" not in sent or sent.get("reuse_existing") == "on",
    }


def _form_context(
    request: Request,
    form: dict[str, Any],
    errors: dict[str, str] | None = None,
    status: str | None = None,
    description: str = "",
    describe_status: str | None = None,
    describe_state: str | None = None,
) -> dict[str, Any]:
    cost_enabled = getattr(request.state, "ai_enabled", False)
    return {
        "cost_enabled": cost_enabled,
        "cost_hint": COST_HINT,
        "description": description,
        "describe_status": describe_status,
        "describe_state": describe_state,
        "describe_hint": DESCRIBE_HINT,
        "preference_labels": PREFERENCE_LABELS,
        "form": form,
        "errors": errors or {},
        "plan_status": status,
        "lunch_chosen": Meal.LUNCH.value in form["meals"],
    }


@router.get("/")
def plan_new(
    request: Request,
    start: str | None = None,
    days: str | None = None,
    people: str | None = None,
    leftovers: str | None = None,
) -> HTMLResponse:
    meals = request.query_params.getlist("meals")
    values = _form_values(request, start, days, people, meals, leftovers)
    template = FORM_PARTIAL if request.headers.get("hx-request") == "true" else PAGE
    return render(request, template, **_form_context(request, values))


@router.post("/plans", response_model=None)
def create_plan(
    request: Request,
    service: PlanServiceDep,
    finder: SuggestionServiceDep,
    start: Annotated[str, Form()] = "",
    days: Annotated[str, Form()] = "",
    people: Annotated[str, Form()] = "",
    meals: Annotated[list[str] | None, Form()] = None,
    leftovers: Annotated[str, Form()] = LeftoverMode.NONE.value,
    seed: Annotated[str, Form()] = "",
    preferences: Annotated[list[str] | None, Form()] = None,
    reuse_existing: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
) -> HTMLResponse | RedirectResponse:
    submitted = _submitted_values(
        start, days, people, meals, leftovers, seed, preferences, reuse_existing
    )
    typed = _cut_description(description)  # only re-rendered in the box
    htmx = request.headers.get("hx-request") == "true"
    try:
        plan_form = PlanForm(
            start=start,
            days=days,
            people=people,
            meals=meals or [],
            leftovers=leftovers,
            seed=seed,
            preferences=preferences or [],
            reuse_existing=reuse_existing,
        )
    except ValidationError as exc:
        context = _form_context(request, submitted, errors=field_errors(exc), description=typed)
        return _invalid_form(request, context, htmx)
    if htmx:
        return start_run(request, RunKind.CREATE, create_work(plan_form.to_request()))
    try:
        plan_id = run_create(service, finder, plan_form.to_request())
    except MealieError as exc:
        context = _form_context(request, submitted, status=exc.user_message, description=typed)
        return render(request, PAGE, **context)
    return RedirectResponse(f"/plans/{plan_id}", status_code=303)


def _submitted_values(
    start: str,
    days: str,
    people: str,
    meals: list[str] | None,
    leftovers: str,
    seed: str,
    preferences: list[str] | None,
    reuse_existing: str,
) -> dict[str, Any]:
    """The posted plan fields as form values, not validated."""
    return {
        "preferences": preferences or [],
        "reuse_existing": reuse_existing == "on",
        "start": start.strip(),
        "days": days.strip(),
        "people": people.strip(),
        "meals": _known_meals(meals or []),
        "leftovers": leftovers.strip(),
        "seed": seed.strip(),
    }


def _cut_description(raw: str) -> str:
    """The description as the box counts it: a line break is one character."""
    return raw.replace("\r\n", "\n")[:MAX_DESCRIPTION]


@router.post("/plans/describe")
def describe(
    request: Request,
    providers: ProviderServiceDep,
    start: Annotated[str, Form()] = "",
    days: Annotated[str, Form()] = "",
    people: Annotated[str, Form()] = "",
    meals: Annotated[list[str] | None, Form()] = None,
    leftovers: Annotated[str, Form()] = LeftoverMode.NONE.value,
    seed: Annotated[str, Form()] = "",
    preferences: Annotated[list[str] | None, Form()] = None,
    reuse_existing: Annotated[str, Form()] = "",
    description: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Fill the plan form from a description; plans and stores nothing (F81)."""
    values = _submitted_values(
        start, days, people, meals, leftovers, seed, preferences, reuse_existing
    )
    typed = _cut_description(description)
    status, state = None, None
    if typed.strip():
        found = describe_plan(providers, typed, get_clock(request).today())
        if found is None:
            status, state = DESCRIBE_FAILED, "error"
        else:
            values, left_out = apply_description(values, found.settings)
            left_out = left_out or found.unsupported
            status = DESCRIBE_FILLED + (DESCRIBE_LEFT_OUT if left_out else "")
            state = "success"
    context = _form_context(
        request, values, description=typed, describe_status=status, describe_state=state
    )
    template = FORM_PARTIAL if request.headers.get("hx-request") == "true" else PAGE
    return render(request, template, **context)


def _invalid_form(request: Request, context: dict[str, Any], htmx: bool) -> HTMLResponse:
    """The 422 answer: the whole page, or just the form swapped over itself for HTMX."""
    response = render(request, FORM_PARTIAL if htmx else PAGE, status_code=422, **context)
    if htmx:
        response.headers["HX-Retarget"] = "#plan-form"
        response.headers["HX-Reswap"] = "outerHTML"
    return response


@router.get("/plans")
def plan_list(request: Request, service: PlanServiceDep) -> HTMLResponse:
    """The stored plans, so one whose page was closed can be found (N1)."""
    plans = service.summaries(run_registry(request).active_create_plan_id)
    return render(request, "pages/plan_list.html", plans=plans)


@router.get("/plans/{plan_id}")
def plan_view(request: Request, plan_id: int, service: PlanServiceDep) -> HTMLResponse:
    plan = service.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return _render_plan(
        request,
        plan,
        warning=plan.status != PlanStatus.DRAFT.value,
        discovery_status=service.take_discovery_status(plan_id),
    )


def _summary(outcome: SaveOutcome) -> str:
    """The one-line result of a save, with the list name or the list failure."""
    if outcome.nothing_to_save:
        return SAVE_NOTHING_TO_DO
    if outcome.nothing_new:
        return SAVE_NOTHING_NEW
    parts: list[str] = []
    total = outcome.saved + outcome.failed
    if total:
        text = SAVE_SUMMARY.format(saved=outcome.saved, total=total)
        if outcome.failed:
            text += SAVE_SUMMARY_FAILED.format(failed=outcome.failed)
        parts.append(text)
    if outcome.removed:
        noun = "entry" if outcome.removed == 1 else "entries"
        parts.append(SAVE_REMOVED.format(removed=outcome.removed, noun=noun))
    if outcome.list_error is not None:
        parts.append(SAVE_LIST_FAILED.format(error=outcome.list_error))
    elif outcome.list_name is not None:
        parts.append(SAVE_LIST_CREATED.format(name=outcome.list_name))
    return ". ".join(parts)


def _classify_text(plan: PlanView, provider_name: str | None) -> str | None:
    """The classification notice for the plan, if a step failed and AI is still on (N2)."""
    if not provider_name:
        return None
    if plan.classification_failed:
        return CLASSIFY_FAILED.format(name=provider_name)
    if plan.ingredients_failed:
        return CLASSIFY_INGREDIENTS_FAILED.format(name=provider_name)
    return None


def _counted_text(plan: PlanView) -> str | None:
    """The line naming the meals already in Mealie that the plan counted (F82)."""
    count = len(plan.counted)
    if not count:
        return None
    noun = "meal" if count == 1 else "meals"
    return COUNTED_MEALS.format(count=count, noun=noun, names=", ".join(plan.counted))


def _render_plan(
    request: Request,
    plan: PlanView,
    *,
    warning: bool,
    status: str | None = None,
    edit_status: str | None = None,
    options: SlotOptions | None = None,
    status_code: int = 200,
    discovery_status: str | None = None,
    suggestion_status: str | None = None,
) -> HTMLResponse:
    template = "partials/plan_grid.html" if request.headers.get("hx-request") == "true" else None
    provider_name = getattr(request.state, "ai_provider_name", None)
    classify_text = _classify_text(plan, provider_name)
    missing_model_name = getattr(request.state, "ai_model_missing_name", None)
    return render(
        request,
        template or "pages/plan.html",
        status_code=status_code,
        plan=plan,
        ai_enabled=getattr(request.state, "ai_enabled", True),
        ai_disabled_text=AI_DISABLED_NOTICE,
        model_notice_text=(
            MODEL_NOTICE.format(name=missing_model_name) if missing_model_name else None
        ),
        classify_text=classify_text,
        counted_text=_counted_text(plan),
        discovery_status=discovery_status,
        suggestion_status=suggestion_status,
        no_recipe_text=NO_RECIPE_SLOT,
        no_options_text=NO_SWAP_OPTIONS,
        save_warning=ALREADY_SAVED_WARNING if warning else None,
        save_status=status,
        edit_status=edit_status,
        options=options,
        saved_text=SAVE_RESULT_SAVED,
        failed_text=SAVE_RESULT_FAILED,
        preference_labels=PREFERENCE_LABELS,
    )


def _edited(
    request: Request,
    plans: PlanService,
    plan_id: int,
    *,
    edit_status: str | None = None,
    options: SlotOptions | None = None,
    status_code: int = 200,
    discovery_status: str | None = None,
    suggestion_status: str | None = None,
) -> HTMLResponse:
    """Render the plan section after an edit; the save warning follows the stored status."""
    plan = plans.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return _render_plan(
        request,
        plan,
        warning=plan.status != PlanStatus.DRAFT.value,
        edit_status=edit_status,
        options=options,
        status_code=status_code,
        discovery_status=discovery_status,
        suggestion_status=suggestion_status,
    )


@router.post("/suggestions/{suggestion_id}/approve")
def approve_suggestion(
    request: Request,
    suggestion_id: int,
    plans: PlanServiceDep,
    reviewer: SuggestionServiceDep,
    allow_site: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Import a suggested recipe through Mealie and place it if it still fits (F07)."""
    if reviewer is None:
        raise HTTPException(status_code=409, detail=MEALIE_NOT_CONNECTED)
    result = reviewer.approve(suggestion_id, allow_site=allow_site == "on")
    if result is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return _edited(request, plans, result.plan_id, suggestion_status=result.status_text)


@router.post("/suggestions/{suggestion_id}/deny")
def deny_suggestion(
    request: Request,
    suggestion_id: int,
    plans: PlanServiceDep,
    reviewer: SuggestionServiceDep,
    block_site: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Remember a suggested URL as denied; the plan is left alone (F07)."""
    if reviewer is None:
        raise HTTPException(status_code=409, detail=MEALIE_NOT_CONNECTED)
    result = reviewer.deny(suggestion_id, block_site=block_site == "on")
    if result is None:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return _edited(request, plans, result.plan_id, suggestion_status=result.status_text)


@router.post("/plans/{plan_id}/suggestions/find")
def find_suggestions(
    request: Request, plan_id: int, plans: PlanServiceDep, finder: SuggestionServiceDep
) -> HTMLResponse:
    """Run web discovery again for a plan (F07)."""
    if plans.get(plan_id) is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    if finder is None:
        return _edited(request, plans, plan_id, edit_status=MEALIE_NOT_CONNECTED)
    found = finder.discover(plan_id)
    plans.take_discovery_status(plan_id)  # this result replaces any message not yet shown
    status = found.status
    if status is None and found.asked > 0 and found.stored == 0:
        status = DISCOVERY_NOTHING_NEW
    return _edited(request, plans, plan_id, discovery_status=status)


@router.get("/plans/{plan_id}/slots/{slot_id}/options")
def slot_options(
    request: Request, plan_id: int, slot_id: int, plans: PlanServiceDep, editor: PlanEditServiceDep
) -> HTMLResponse:
    """Open the list of recipes the variety rule allows in one slot (F10)."""
    try:
        options = editor.options(plan_id, slot_id)
    except MealieError as exc:
        return _edited(request, plans, plan_id, edit_status=exc.user_message)
    if options is None:
        raise HTTPException(status_code=404, detail="Slot not found")
    return _edited(request, plans, plan_id, options=options)


@router.post("/plans/{plan_id}/slots/{slot_id}/swap")
def swap_slot(
    request: Request,
    plan_id: int,
    slot_id: int,
    plans: PlanServiceDep,
    editor: PlanEditServiceDep,
    recipe_id: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Swap one slot for another allowed library recipe (F10)."""
    try:
        result = editor.swap(plan_id, slot_id, recipe_id.strip())
    except MealieError as exc:
        return _edited(request, plans, plan_id, edit_status=exc.user_message)
    if result is SwapResult.NOT_FOUND:
        raise HTTPException(status_code=404, detail="Slot not found")
    if result is SwapResult.NOT_ALLOWED:
        return _edited(request, plans, plan_id, edit_status=SWAP_NOT_ALLOWED, status_code=422)
    return _edited(request, plans, plan_id)


@router.post("/plans/{plan_id}/slots/{slot_id}/clear")
def clear_slot(
    request: Request, plan_id: int, slot_id: int, plans: PlanServiceDep, editor: PlanEditServiceDep
) -> HTMLResponse:
    """Leave one slot empty (F10)."""
    if not editor.clear(plan_id, slot_id):
        raise HTTPException(status_code=404, detail="Slot not found")
    return _edited(request, plans, plan_id)


@router.post("/plans/{plan_id}/regenerate")
def regenerate_plan(
    request: Request,
    plan_id: int,
    plans: PlanServiceDep,
    finder: SuggestionServiceDep,
    seed: Annotated[str, Form()] = "",
) -> HTMLResponse:
    """Replace all slots with a new planner result under a new seed (F10)."""
    if request.headers.get("hx-request") == "true":
        if plans.get(plan_id) is None:
            raise HTTPException(status_code=404, detail="Plan not found")
        work = regenerate_work(plan_id, _seed_or_none(seed))
        return start_run(request, RunKind.REGENERATE, work, plan_id)
    try:
        found = run_regenerate(plans, finder, plan_id, _seed_or_none(seed))
    except MealieError as exc:
        return _edited(request, plans, plan_id, edit_status=exc.user_message)
    if not found:
        raise HTTPException(status_code=404, detail="Plan not found")
    message = plans.take_discovery_status(plan_id)
    return _edited(request, plans, plan_id, discovery_status=message)


def _seed_or_none(raw: str) -> int | None:
    try:
        number = int(raw.strip())
    except ValueError:
        return None
    return number if 0 <= number < MAX_SEED else None


@router.post("/plans/{plan_id}/save")
def save_plan(
    request: Request,
    plan_id: int,
    plans: PlanServiceDep,
    saver: SaveServiceDep,
    guard: SaveGuardDep,
) -> HTMLResponse:
    """Write the plan to Mealie and show per-slot results (F10)."""
    plan = plans.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    warning = plan.status != PlanStatus.DRAFT.value
    if saver is None:
        return _render_plan(request, plan, warning=warning, status=MEALIE_NOT_CONNECTED)
    if not guard.acquire(plan_id):
        return _render_plan(request, plan, warning=warning, status=SAVE_IN_PROGRESS)
    try:
        outcome = saver.save(plan_id)
    finally:
        guard.release(plan_id)
    if outcome is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    fresh = plans.get(plan_id)
    if fresh is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return _render_plan(request, fresh, warning=outcome.already_saved, status=_summary(outcome))
