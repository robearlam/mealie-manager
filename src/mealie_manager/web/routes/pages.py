"""Guarded placeholder pages. T003 and T004 replace the handlers for ``/settings`` and ``/``."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from mealie_manager.web.rendering import render

router = APIRouter()


@router.get("/")
def plan_new(request: Request) -> HTMLResponse:
    return render(request, "pages/plan_new.html")


@router.get("/settings")
def settings_page(request: Request) -> HTMLResponse:
    return render(request, "pages/settings.html")


@router.get("/plans/{plan_id}")
def plan_view(plan_id: int) -> HTMLResponse:
    raise HTTPException(status_code=404, detail="Plan not found")
