"""Guarded placeholder pages. T004 replaces the handler for ``/``."""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from mealie_manager.web.rendering import render

router = APIRouter()


@router.get("/")
def plan_new(request: Request) -> HTMLResponse:
    return render(request, "pages/plan_new.html")


@router.get("/plans/{plan_id}")
def plan_view(plan_id: int) -> HTMLResponse:
    raise HTTPException(status_code=404, detail="Plan not found")
