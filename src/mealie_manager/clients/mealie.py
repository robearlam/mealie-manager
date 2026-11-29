"""Mealie API client. Raw JSON stays in this file (ADR-005)."""

from types import TracebackType
from typing import Any, Self

import httpx

from mealie_manager.domain.models import MealieAbout, major_version

TIMEOUT = httpx.Timeout(10.0)
RETRY_STATUSES = {502, 503, 504}
MIN_MAJOR_VERSION = 2


class MealieError(Exception):
    """Base for Mealie failures; ``user_message`` is safe to show and never has the key."""

    @property
    def user_message(self) -> str:
        return "Mealie returned an error"


class MealieAuthError(MealieError):
    def __init__(self, status: int = 401) -> None:
        super().__init__(f"Mealie rejected the API key ({status})")

    @property
    def user_message(self) -> str:
        return "Mealie rejected the API key (401)"


class MealieUnreachableError(MealieError):
    def __init__(self, url: str) -> None:
        super().__init__(f"Could not reach Mealie at {url}")
        self.url = url

    @property
    def user_message(self) -> str:
        return f"Could not reach Mealie at {self.url}"


class MealieVersionError(MealieError):
    def __init__(self, version: str) -> None:
        super().__init__(f"Mealie v2 or later is required (found {version})")
        self.version = version

    @property
    def user_message(self) -> str:
        return f"Mealie v2 or later is required (found {self.version})"


class MealieApiError(MealieError):
    def __init__(self, status: int, detail: str = "") -> None:
        super().__init__(f"Mealie returned an error ({status})")
        self.status = status
        self.detail = detail

    @property
    def user_message(self) -> str:
        return f"Mealie returned an error ({self.status})"


def check_version(about: MealieAbout) -> None:
    """Raise MealieVersionError when the parsed major version is below 2 (unparseable passes)."""
    major = major_version(about.version)
    if major is not None and major < MIN_MAJOR_VERSION:
        raise MealieVersionError(about.version)


class MealieClient:
    """Synchronous client for the Mealie v2 API."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url
        # A trailing slash makes httpx merge relative paths under any sub-path.
        self._http = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
            transport=transport,
        )

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def about(self) -> MealieAbout:
        """Return Mealie's version (``GET /api/app/about``)."""
        body = self._get_json("api/app/about")
        version = body.get("version")
        if not isinstance(version, str) or not version:
            raise MealieApiError(200, "missing version")
        return MealieAbout(version=version)

    def recipe_count(self) -> int:
        """Return how many recipes the library holds (``GET /api/recipes?perPage=1``)."""
        body = self._get_json("api/recipes", params={"page": 1, "perPage": 1})
        total = body.get("total")
        if not isinstance(total, int) or isinstance(total, bool):
            raise MealieApiError(200, "missing total")
        return total

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._get(path, params)
        if response.status_code in (401, 403):
            raise MealieAuthError(response.status_code)
        if not response.is_success:
            raise MealieApiError(response.status_code, response.text[:200])
        try:
            body = response.json()
        except ValueError as exc:
            raise MealieApiError(response.status_code, "response is not JSON") from exc
        if not isinstance(body, dict):
            raise MealieApiError(response.status_code, "unexpected response shape")
        return body

    def _get(self, path: str, params: dict[str, Any] | None) -> httpx.Response:
        """GET with one retry on connect errors and 502/503/504 (GETs are idempotent)."""
        for attempt in (1, 2):
            try:
                response = self._http.get(path, params=params)
            except httpx.TransportError as exc:
                if attempt == 1 and isinstance(exc, httpx.ConnectError):
                    continue
                raise MealieUnreachableError(self._base_url) from exc
            if attempt == 1 and response.status_code in RETRY_STATUSES:
                continue
            return response
        raise AssertionError("unreachable")  # pragma: no cover
