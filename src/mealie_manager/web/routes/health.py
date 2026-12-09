"""Health check route."""

from fastapi import APIRouter, Request

router = APIRouter()


@router.get("/healthz")
def healthz(request: Request) -> dict[str, str]:
    """Report liveness and the app's version (PRD 012 F1)."""
    return {"status": "ok", "version": str(request.app.state.app_version)}
