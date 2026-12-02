"""The progress overlay of a background plan run (ADR-015). Guarded by the app factory."""

from functools import partial

from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from mealie_manager.services.plan_run import (
    PlanRunRegistry,
    RunEnvironment,
    RunKind,
    RunStatus,
    RunView,
    RunWork,
    execute_run,
)
from mealie_manager.web.rendering import render

OVERLAY = "partials/run_overlay.html"

router = APIRouter()


def run_registry(request: Request) -> PlanRunRegistry:
    registry: PlanRunRegistry = request.app.state.runs
    return registry


def _overlay(request: Request, run: RunView) -> HTMLResponse:
    return render(request, OVERLAY, run=run)


def start_run(
    request: Request, kind: RunKind, work: RunWork, plan_id: int | None = None
) -> HTMLResponse:
    """Launch ``work`` unless a run is active, and show whichever run that is."""
    registry = run_registry(request)
    run, new = registry.start(kind, plan_id)
    if new:
        state = request.app.state
        env = RunEnvironment(
            state.session_factory,
            state.settings.secret_key,
            state.mealie_transport,
            state.finder_factory,
            state.classifier_factory,
            state.clock,
        )
        state.run_launcher(partial(execute_run, env, registry, run.id, work))
    return _overlay(request, run)


def _redirect(location: str) -> Response:
    return Response(status_code=204, headers={"HX-Redirect": location})


@router.get("/runs/{run_id}")
def run_progress(request: Request, run_id: str) -> Response:
    run = run_registry(request).get(run_id)
    if run is None:
        return _redirect("/plans")
    if run.status is RunStatus.FINISHED:
        return _redirect(f"/plans/{run.plan_id}")
    return _overlay(request, run)


@router.get("/runs/{run_id}/dismiss")
def dismiss_run(run_id: str) -> HTMLResponse:
    """Empty the overlay container; the run itself is left alone."""
    return HTMLResponse("")
