"""Mealie API client. Raw JSON stays in this file (ADR-005)."""

import math
import re
from collections.abc import Sequence
from datetime import date
from types import TracebackType
from typing import Any, Self
from urllib.parse import quote

import httpx

from mealie_manager.domain.models import (
    IngredientLine,
    IngredientUpdate,
    MealieAbout,
    MealplanEntry,
    NamedRef,
    Nutrition,
    ParsedIngredient,
    RecipeDetail,
    RecipePage,
    RecipeSummary,
    ScrapePreview,
    ShoppingList,
    major_version,
)

RECIPE_PAGE_SIZE = 100
TIMEOUT = httpx.Timeout(10.0)
SCRAPE_TIMEOUT = httpx.Timeout(30.0)
RETRY_STATUSES = {502, 503, 504}
MIN_MAJOR_VERSION = 2
MAX_YIELD_DIGITS = 6
_WHOLE_NUMBER = re.compile(r"[0-9]+")


class MealieError(Exception):
    """Base for Mealie failures; ``user_message`` is safe to show and never has the key."""

    @property
    def user_message(self) -> str:
        return str(self) or "Mealie returned an error"


class MealieAuthError(MealieError):
    def __init__(self, status: int = 401) -> None:
        # Mealie answers 401 or 403 for a bad key; the user always sees 401.
        super().__init__("Mealie rejected the API key (401)")
        self.status = status


class MealieUnreachableError(MealieError):
    def __init__(self, url: str) -> None:
        super().__init__(f"Could not reach Mealie at {url}")
        self.url = url


class MealieVersionError(MealieError):
    def __init__(self, version: str) -> None:
        super().__init__(f"Mealie v2 or later is required (found {version})")
        self.version = version


class MealieRedirectError(MealieError):
    """Mealie answered 3xx; redirects are never followed and the target is never shown."""

    def __init__(self, status: int) -> None:
        super().__init__(
            f"Mealie redirected the request ({status}) — check the URL, including http or https"
        )
        self.status = status


class MealieApiError(MealieError):
    def __init__(self, status: int, detail: str = "") -> None:
        super().__init__(f"Mealie returned an error ({status})")
        self.status = status
        self.detail = detail


def _check_status(response: httpx.Response) -> None:
    """Raise the matching MealieError for a non-2xx reply; redirects are not followed."""
    status = response.status_code
    if status in (401, 403):
        raise MealieAuthError(status)
    if 300 <= status < 400:
        raise MealieRedirectError(status)
    if not response.is_success:
        raise MealieApiError(status, response.text[:200])


def check_version(about: MealieAbout) -> None:
    """Raise MealieVersionError when the parsed major version is below 2 (unparseable passes)."""
    major = major_version(about.version)
    if major is not None and major < MIN_MAJOR_VERSION:
        raise MealieVersionError(about.version)


def _servings(value: object) -> int | None:
    """Whole servings from Mealie's ``recipeServings``, or None when missing or under 1.

    Real Mealie (v2.8) sends a float such as ``3.0``; a fractional value is rounded down.
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    whole = int(value)
    return whole if whole >= 1 else None


def _yield_servings(value: object) -> int | None:
    """Servings from a preview's ``recipeYield``: its first whole number (PRD 006 C1, ADR-019).

    A string, or the first string entry of a list that holds a number. The text is controlled by
    the page, so a number too long to be servings gives None.
    """
    candidates = value if isinstance(value, list) else [value]
    for candidate in candidates:
        if isinstance(candidate, str) and (found := _WHOLE_NUMBER.search(candidate)):
            digits = found.group()
            if len(digits) > MAX_YIELD_DIGITS:
                return None
            return int(digits) or None
    return None


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _figure(value: object) -> str | None:
    """A nutrition figure as text: a non-empty string, or a finite number; else None."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int) or (isinstance(value, float) and math.isfinite(value)):
        return str(value)
    return _optional_str(value)


def _nutrition(value: object) -> Nutrition:
    if not isinstance(value, dict):
        return Nutrition()
    return Nutrition(_figure(value.get("calories")), _figure(value.get("proteinContent")))


def _date_updated(value: object) -> str | None:
    """``dateUpdated`` in one spelling, because the cache compares it as text (ADR-004).

    Real Mealie (v2.8) ends it with ``Z`` in a recipe's detail and ``+00:00`` in the list.
    """
    text = _optional_str(value)
    if text is None or not text.endswith("Z"):
        return text
    return f"{text.removesuffix('Z')}+00:00"


def _entry_id(value: object) -> str | None:
    """A meal-plan entry id as str: Mealie v2 returns an integer, older shapes a string."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return str(value)
    return _optional_str(value)


def _identity(item: object) -> tuple[str, str, str]:
    """Return ``(id, slug, name)`` of a recipe JSON object, or raise MealieApiError."""
    if not isinstance(item, dict):
        raise MealieApiError(200, "unexpected recipe shape")
    values = [item.get(key) for key in ("id", "slug", "name")]
    if not all(isinstance(value, str) and value for value in values):
        raise MealieApiError(200, "recipe is missing id, slug or name")
    recipe_id, slug, name = (str(value) for value in values)
    return recipe_id, slug, name


def _tag_names(body: dict[str, Any]) -> frozenset[str]:
    """Lower-cased names from Mealie's ``tags`` and ``recipeCategory`` arrays, merged (C4)."""
    names: set[str] = set()
    for field in ("tags", "recipeCategory"):
        entries = body.get(field)
        if not isinstance(entries, list):
            continue
        for entry in entries:
            name = entry.get("name") if isinstance(entry, dict) else None
            if isinstance(name, str) and name.strip():
                names.add(name.strip().lower())
    return frozenset(names)


def _summary(item: object) -> RecipeSummary:
    recipe_id, slug, name = _identity(item)
    if not isinstance(item, dict):  # pragma: no cover - _identity rejected it
        raise MealieApiError(200, "unexpected recipe shape")
    return RecipeSummary(
        recipe_id, slug, name, _date_updated(item.get("dateUpdated")), _tag_names(item)
    )


def _ingredient_line(raw: object) -> IngredientLine:
    """Map one ``recipeIngredient`` entry: food name, else note, display, originalText."""
    if not isinstance(raw, dict):
        return IngredientLine(None, "")
    food = raw.get("food")
    food_name = _optional_str(food.get("name")) if isinstance(food, dict) else None
    text = next(
        (
            value
            for key in ("note", "display", "originalText")
            if (value := _optional_str(raw.get(key))) is not None
        ),
        "",
    )
    return IngredientLine(food_name, text)


def _scrape_line(raw: object) -> IngredientLine:
    """Map a test-scrape entry, which real Mealie sends as a plain string (ADR-017, PRD 005 C1)."""
    if isinstance(raw, str):
        return IngredientLine(None, raw.strip())
    return _ingredient_line(raw)


def _scrape_preview(body: dict[str, Any], url: str) -> ScrapePreview:
    """Map a test-scrape reply; a blank name or no usable ingredient line is an error."""
    name = _optional_str(body.get("name"))
    if name is None or not name.strip():
        raise MealieApiError(200, "page has no recipe name")
    raw_lines = body.get("recipeIngredient")
    lines = raw_lines if isinstance(raw_lines, list) else []
    ingredients = tuple(
        line
        for line in (_scrape_line(raw) for raw in lines)
        if line.food_name is not None or line.text
    )
    if not ingredients:
        raise MealieApiError(200, "page has no ingredients")
    return ScrapePreview(
        name=name,
        ingredients=ingredients,
        servings=_servings(body.get("recipeServings")) or _yield_servings(body.get("recipeYield")),
        url=url,
        nutrition=_nutrition(body.get("nutrition")),
    )


def _mealplan_entry(item: object) -> MealplanEntry:
    """Map one meal-plan JSON object; ``date`` is required, notes have no ``recipeId``."""
    if not isinstance(item, dict):
        raise MealieApiError(200, "unexpected mealplan shape")
    raw_date = item.get("date")
    if not isinstance(raw_date, str):
        raise MealieApiError(200, "mealplan entry is missing its date")
    try:
        day = date.fromisoformat(raw_date[:10])
    except ValueError:
        raise MealieApiError(200, "mealplan entry has an invalid date") from None
    entry_type = item.get("entryType")
    return MealplanEntry(
        date=day,
        entry_type=entry_type if isinstance(entry_type, str) else "",
        recipe_id=_optional_str(item.get("recipeId")),
        title=_optional_str(item.get("title")),
    )


def _parsed_quantity(value: object) -> float:
    """The parser's quantity; missing or null is 0, anything but a finite number is an error."""
    if value is None:
        return 0.0
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise MealieApiError(200, "unexpected quantity")
    try:
        quantity = float(value)
    except OverflowError:
        raise MealieApiError(200, "unexpected quantity") from None
    if not math.isfinite(quantity):
        raise MealieApiError(200, "unexpected quantity")
    return quantity


def _parsed_ref(value: object) -> NamedRef | None:
    """A parsed unit or food; None when null or without a name. The id is optional."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise MealieApiError(200, "unexpected unit or food shape")
    name = value.get("name")
    if not isinstance(name, str) or not name.strip():
        return None
    return NamedRef(name, _optional_str(value.get("id")))


def _parsed_ingredient(item: object) -> ParsedIngredient:
    raw = item.get("ingredient") if isinstance(item, dict) else None
    if not isinstance(raw, dict):
        raise MealieApiError(200, "unexpected parser reply")
    note = raw.get("note")
    return ParsedIngredient(
        quantity=_parsed_quantity(raw.get("quantity")),
        unit=_parsed_ref(raw.get("unit")),
        food=_parsed_ref(raw.get("food")),
        note=note if isinstance(note, str) else "",
    )


def _named_ref(item: object) -> NamedRef | None:
    """A stored food or unit, or None without a non-empty id and name."""
    if not isinstance(item, dict):
        return None
    ref_id, name = _optional_str(item.get("id")), _optional_str(item.get("name"))
    return None if ref_id is None or name is None else NamedRef(name, ref_id)


def _stored_ref(ref: NamedRef | None) -> dict[str, str | None] | None:
    return None if ref is None else {"id": ref.id, "name": ref.name}


def _rewritten_entry(entry: object, update: IngredientUpdate) -> dict[str, Any]:
    """A copy of a stored line carrying the parse result; refused if the line has changed."""
    line = _ingredient_line(entry)
    if not isinstance(entry, dict) or line.food_name is not None or line.text != update.text:
        raise MealieApiError(200, "ingredient line has changed")
    changed = dict(entry)
    if not changed.get("originalText"):
        changed["originalText"] = _optional_str(entry.get("note")) or line.text
    parsed = update.parsed
    if parsed.food is None:
        changed.update(note=update.text, unit=None, food=None, quantity=0)
    else:
        changed.update(
            quantity=parsed.quantity,
            unit=_stored_ref(parsed.unit),
            food=_stored_ref(parsed.food),
            note=parsed.note,
        )
    return changed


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
        """Return Mealie's version (``GET /api/app/about``).

        Real Mealie serves this route without authentication, so it never reports a bad key;
        ``recipe_count`` is the first authenticated call in the connection test.
        """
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

    def list_recipes(self, page: int) -> RecipePage:
        """Return one page of recipe summaries (``GET /api/recipes``)."""
        body = self._get_json(
            "api/recipes",
            params={"page": page, "perPage": RECIPE_PAGE_SIZE, "orderBy": "dateUpdated"},
        )
        raw_items = body.get("items")
        total_pages = body.get("total_pages")
        if not isinstance(raw_items, list):
            raise MealieApiError(200, "missing items")
        if not isinstance(total_pages, int) or isinstance(total_pages, bool):
            raise MealieApiError(200, "missing total_pages")
        items: list[RecipeSummary] = []
        skipped = 0
        for raw in raw_items:
            try:
                items.append(_summary(raw))
            except MealieApiError:
                skipped += 1
        return RecipePage(items=tuple(items), page=page, total_pages=total_pages, skipped=skipped)

    def get_recipe(self, slug: str) -> RecipeDetail:
        """Return one recipe with its ingredients (``GET /api/recipes/{slug}``)."""
        body = self._get_json(f"api/recipes/{quote(slug, safe='')}")
        recipe_id, recipe_slug, name = _identity(body)
        servings = body.get("recipeServings")
        raw_lines = body.get("recipeIngredient")
        lines = raw_lines if isinstance(raw_lines, list) else []
        return RecipeDetail(
            id=recipe_id,
            slug=recipe_slug,
            name=name,
            servings=_servings(servings),
            org_url=_optional_str(body.get("orgURL")),
            date_updated=_date_updated(body.get("dateUpdated")),
            ingredients=tuple(_ingredient_line(line) for line in lines),
            tags=_tag_names(body),
            nutrition=_nutrition(body.get("nutrition")),
        )

    def mealplans(self, start: date, end: date) -> tuple[MealplanEntry, ...]:
        """Meal-plan entries dated start..end inclusive (GET /api/households/mealplans)."""
        entries: list[MealplanEntry] = []
        page = 1
        while True:
            body = self._get_json(
                "api/households/mealplans",
                params={
                    "start_date": start.isoformat(),
                    "end_date": end.isoformat(),
                    "page": page,
                    "perPage": RECIPE_PAGE_SIZE,
                    # Mealie's default order is not by date; ask for a stable one so paging
                    # cannot skip or repeat entries.
                    "orderBy": "date",
                    "orderDirection": "asc",
                },
            )
            raw_items = body.get("items")
            total_pages = body.get("total_pages")
            if not isinstance(raw_items, list):
                raise MealieApiError(200, "missing items")
            if not isinstance(total_pages, int) or isinstance(total_pages, bool):
                raise MealieApiError(200, "missing total_pages")
            entries.extend(_mealplan_entry(item) for item in raw_items)
            if page >= total_pages:
                return tuple(sorted(entries, key=lambda entry: entry.date))
            page += 1

    def create_mealplan_entry(
        self,
        day: date,
        entry_type: str,
        *,
        recipe_id: str | None = None,
        title: str | None = None,
    ) -> str | None:
        """Add one meal-plan entry; return its Mealie id, or None if the reply has none (F10).

        A recipe entry carries ``recipe_id``; a note carries only ``title``.
        """
        body: dict[str, Any] = {"date": day.isoformat(), "entryType": entry_type}
        if recipe_id is not None:
            body["recipeId"] = recipe_id
        else:
            body["title"] = title or ""
            body["text"] = ""
        reply = self._post_json("api/households/mealplans", body)
        return _entry_id(reply.get("id"))

    def delete_mealplan_entry(self, entry_id: str) -> None:
        """Delete one meal-plan entry; a 404 means it is already gone (F10).

        ``DELETE /api/households/mealplans/{id}``. Never retried (ADR-005).
        """
        try:
            response = self._http.delete(f"api/households/mealplans/{quote(entry_id, safe='')}")
        except httpx.TransportError as exc:
            raise MealieUnreachableError(self._base_url) from exc
        if response.status_code == 404:
            return
        _check_status(response)

    def create_shopping_list(self, name: str) -> ShoppingList:
        """Create an empty shopping list (``POST /api/households/shopping/lists``) (F10)."""
        body = self._post_json("api/households/shopping/lists", {"name": name})
        list_id = _optional_str(body.get("id"))
        if list_id is None:
            raise MealieApiError(200, "shopping list is missing its id")
        return ShoppingList(id=list_id, name=_optional_str(body.get("name")) or name)

    def add_recipe_to_list(self, list_id: str, recipe_id: str) -> None:
        """Add a recipe's ingredients to a list; Mealie merges duplicates (F10)."""
        lists = "api/households/shopping/lists"
        path = f"{lists}/{quote(list_id, safe='')}/recipe/{quote(recipe_id, safe='')}"
        self._post_json(path, {"recipeIncrementQuantity": 1})

    def test_scrape(self, url: str) -> ScrapePreview:
        """Preview what Mealie would import from ``url``; writes nothing (F06, F07).

        ``POST /api/recipes/test-scrape-url``, once, 30 s timeout (ADR-005).
        """
        response = self._post(
            "api/recipes/test-scrape-url", {"url": url, "useOpenAI": False}, SCRAPE_TIMEOUT
        )
        try:
            body = response.json()
        except ValueError as exc:
            raise MealieApiError(response.status_code, "response is not JSON") from exc
        if not isinstance(body, dict):
            raise MealieApiError(response.status_code, "unexpected response shape")
        return _scrape_preview(body, url)

    def create_from_url(self, url: str) -> str:
        """Have Mealie import ``url`` as a recipe; return its slug (F09).

        ``POST /api/recipes/create/url``, once, 30 s timeout (ADR-005).
        """
        response = self._post(
            "api/recipes/create/url", {"url": url, "includeTags": False}, SCRAPE_TIMEOUT
        )
        try:
            slug = response.json()
        except ValueError as exc:
            raise MealieApiError(response.status_code, "response is not JSON") from exc
        if not isinstance(slug, str) or not slug:
            raise MealieApiError(response.status_code, "missing slug")
        return slug

    def parse_ingredients(self, lines: Sequence[str]) -> tuple[ParsedIngredient, ...]:
        """Have Mealie's NLP parser read ``lines``, one result each, in order (ADR-021).

        ``POST /api/parser/ingredients``, once, 30 s timeout; it changes nothing in Mealie.
        """
        payload = {"parser": "nlp", "ingredients": list(lines)}
        response = self._post("api/parser/ingredients", payload, SCRAPE_TIMEOUT)
        try:
            body = response.json()
        except ValueError as exc:
            raise MealieApiError(response.status_code, "response is not JSON") from exc
        if not isinstance(body, list) or len(body) != len(lines):
            raise MealieApiError(response.status_code, "unexpected parser reply")
        return tuple(_parsed_ingredient(item) for item in body)

    def list_foods(self) -> tuple[NamedRef, ...]:
        """Every food in Mealie (``GET /api/foods``)."""
        return self._list_named("api/foods")

    def list_units(self) -> tuple[NamedRef, ...]:
        """Every unit in Mealie (``GET /api/units``)."""
        return self._list_named("api/units")

    def create_food(self, name: str) -> NamedRef:
        """Create a food (``POST /api/foods``), once."""
        return self._create_named("api/foods", name)

    def create_unit(self, name: str) -> NamedRef:
        """Create a unit (``POST /api/units``), once."""
        return self._create_named("api/units", name)

    def save_parsed_ingredients(self, slug: str, updates: Sequence[IngredientUpdate]) -> None:
        """Rewrite the named lines of a recipe, leaving the rest as read (ADR-021).

        Reads the recipe, then one ``PATCH /api/recipes/{slug}`` with only ``recipeIngredient``
        and ``settings``. A line that changed or gained a food since parsing sends no PATCH.
        """
        path = f"api/recipes/{quote(slug, safe='')}"
        body = self._get_json(path)
        lines, settings = body.get("recipeIngredient"), body.get("settings")
        if not isinstance(lines, list) or not isinstance(settings, dict):
            raise MealieApiError(200, "unexpected recipe shape")
        changed = list(lines)
        for update in updates:
            if not 0 <= update.index < len(lines):
                raise MealieApiError(200, "ingredient line has changed")
            changed[update.index] = _rewritten_entry(lines[update.index], update)
        payload = {
            "recipeIngredient": changed,
            "settings": {**settings, "disableAmount": False},
        }
        self._patch(path, payload, SCRAPE_TIMEOUT)

    def _list_named(self, path: str) -> tuple[NamedRef, ...]:
        items = self._get_json(path, params={"perPage": -1}).get("items")
        if not isinstance(items, list):
            raise MealieApiError(200, "missing items")
        return tuple(ref for item in items if (ref := _named_ref(item)) is not None)

    def _create_named(self, path: str, name: str) -> NamedRef:
        response = self._post(path, {"name": name}, SCRAPE_TIMEOUT)
        try:
            body = response.json()
        except ValueError as exc:
            raise MealieApiError(response.status_code, "response is not JSON") from exc
        ref = _named_ref(body)
        if ref is None:
            raise MealieApiError(response.status_code, "missing id or name")
        return ref

    def _patch(self, path: str, payload: dict[str, Any], timeout: httpx.Timeout) -> None:
        """PATCH JSON once (writes are never retried, ADR-005); map failures to MealieError."""
        try:
            response = self._http.patch(path, json=payload, timeout=timeout)
        except httpx.TransportError as exc:
            raise MealieUnreachableError(self._base_url) from exc
        _check_status(response)

    def _post(
        self, path: str, payload: dict[str, Any], timeout: httpx.Timeout | None = None
    ) -> httpx.Response:
        """POST JSON once (writes are never retried, ADR-005); map failures to MealieError."""
        try:
            if timeout is None:
                response = self._http.post(path, json=payload)
            else:
                response = self._http.post(path, json=payload, timeout=timeout)
        except httpx.TransportError as exc:
            raise MealieUnreachableError(self._base_url) from exc
        _check_status(response)
        return response

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        """POST JSON once; return the JSON object or ``{}`` when the reply is not one."""
        response = self._post(path, payload)
        try:
            body = response.json()
        except ValueError:
            return {}
        return body if isinstance(body, dict) else {}

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self._get(path, params)
        _check_status(response)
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
