"""Same-origin check for state-changing requests (ADR-008)."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import PlainTextResponse

from mealie_manager.security import origin_allowed

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


async def csrf_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if request.method in UNSAFE_METHODS and not origin_allowed(
        request.headers.get("origin"),
        request.headers.get("referer"),
        request.headers.get("host"),
    ):
        return PlainTextResponse("Cross-origin request refused", status_code=403)
    return await call_next(request)
