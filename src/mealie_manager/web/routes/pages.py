"""Plan form (``/``), plan creation and the plan page (F03). Guarded by the app factory."""

import datetime as dt
from typing import Annotated, Any

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError

from mealie_manager.clients.mealie import MealieError
from mealie_manager.domain.models import MEAL_ORDER, LeftoverMode, Meal
from mealie_manager.web.deps import PlanServiceDep, get_clock
from mealie_manager.web.forms import (
    DAYS_RANGE_BOUNDS,
    PEOPLE_RANGE_BOUNDS,
    PlanForm,
    field_errors,
)
from mealie_manager.web.messages import NO_RECIPE_SLOT
from mealie_manager.web.rendering import render

router = APIRouter()

PAGE = "pages/plan_new.html"
FORM_PARTIAL = "partials/plan_form.html"
DEFAULT_DAYS = 7
DEFAULT_PEOPLE = 2


def _known_meals(raw: list[str]) -> list[str]:
    """Known meal values, de-duplicated, in breakfast, lunch, dinner order."""
    return [meal.value for meal in MEAL_ORDER if meal.value in raw]


def _in_range(raw: str | None, bounds: tuple[int, int], default: int) -> int:
    try:
        number = int((raw or "").strip())
    except ValueError:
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
    }


def _form_context(
    form: dict[str, Any], errors: dict[str, str] | None = None, status: str | None = None
) -> dict[str, Any]:
    return {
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
    return render(request, template, **_form_context(values))


@router.post("/plans", response_model=None)
def create_plan(
    request: Request,
    service: PlanServiceDep,
    start: Annotated[str, Form()] = "",
    days: Annotated[str, Form()] = "",
    people: Annotated[str, Form()] = "",
    meals: Annotated[list[str] | None, Form()] = None,
    leftovers: Annotated[str, Form()] = LeftoverMode.NONE.value,
    seed: Annotated[str, Form()] = "",
) -> HTMLResponse | RedirectResponse:
    submitted = {
        "start": start.strip(),
        "days": days.strip(),
        "people": people.strip(),
        "meals": _known_meals(meals or []),
        "leftovers": leftovers.strip(),
        "seed": seed.strip(),
    }
    try:
        plan_form = PlanForm(
            start=start, days=days, people=people, meals=meals or [], leftovers=leftovers, seed=seed
        )
    except ValidationError as exc:
        context = _form_context(submitted, errors=field_errors(exc))
        return render(request, PAGE, status_code=422, **context)
    try:
        plan_id = service.create(plan_form.to_request())
    except MealieError as exc:
        return render(request, PAGE, **_form_context(submitted, status=exc.user_message))
    return RedirectResponse(f"/plans/{plan_id}", status_code=303)


@router.get("/plans/{plan_id}")
def plan_view(request: Request, plan_id: int, service: PlanServiceDep) -> HTMLResponse:
    plan = service.get(plan_id)
    if plan is None:
        raise HTTPException(status_code=404, detail="Plan not found")
    return render(request, "pages/plan.html", plan=plan, no_recipe_text=NO_RECIPE_SLOT)
