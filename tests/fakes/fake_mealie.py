"""In-memory fake of the Mealie v2 API behind an ``httpx.MockTransport``.

Registered so far: ``GET /api/app/about`` (T001), ``GET /api/recipes`` with pagination (T003),
``GET /api/recipes/{slug}`` (T004) and ``GET /api/households/mealplans`` with an inclusive
``start_date``/``end_date`` filter and pagination (T006), and the save writes (T009):
``POST /api/households/mealplans`` (500 when ``fail_mealplan_on`` matches, 404 for an unknown
``recipeId``), ``POST /api/households/shopping/lists`` and
``POST /api/households/shopping/lists/{id}/recipe/{recipe_id}``, and
``DELETE /api/households/mealplans/{id}`` (T024; 404 for an unknown id), and
``POST /api/recipes/test-scrape-url`` (never a write) and ``POST /api/recipes/create/url`` (T015;
both answer 400 for a URL not in ``pages`` and 500 for a host marked with ``mark_local``;
``create/url`` answers 409 for a URL already imported). test-scrape returns ``recipeIngredient`` as
plain strings by default, as real Mealie does (ADR-017); set ``scrape_object_entries`` for objects.
test-scrape sends servings as ``recipeYield`` (``"4 servings"``, omitted when there are none) and
never ``recipeServings`` (ADR-019).
T060 adds ``POST /api/parser/ingredients`` (never a write; finds no food unless scripted with
``parse_as``), ``GET``/``POST /api/foods`` and ``/api/units``, and ``PATCH /api/recipes/{slug}``
with only ``recipeIngredient`` and ``settings``. Imported recipes have full ingredient lines.
``fail_request`` makes any method and path answer an error.
As in real Mealie, the list ends ``dateUpdated`` with ``+00:00`` and the detail with ``Z``.
The task that adds a
``MealieClient`` method adds the matching handler here, together with its contract test.
"""

import datetime as dt
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlsplit

import httpx


class UnexpectedRequestError(AssertionError):
    """The app made a request the fake does not know about."""


@dataclass
class FakeRecipe:
    id: str
    slug: str
    name: str
    ingredients: list[str]
    servings: int | None = None
    org_url: str | None = None
    date_updated: str = "2026-01-01T00:00:00+00:00"  # as the list spells it
    foods: dict[str, str] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)
    categories: list[str] = field(default_factory=list)
    entries: list[dict[str, object]] | None = None  # full lines, once imported or patched
    settings: dict[str, object] = field(
        default_factory=lambda: {
            "public": True,
            "locked": False,
            "showNutrition": False,
            "disableAmount": True,
        }
    )
    calories: str | None = None
    protein: str | None = None


@dataclass(frozen=True)
class FakeLine:
    quantity: float
    unit: str | None
    food: str | None
    note: str


def _entry_name(value: object) -> str | None:
    return str(value["name"]) if isinstance(value, dict) else None


@dataclass
class FakeMealplan:
    id: str
    date: dt.date
    entry_type: str
    title: str | None = None
    recipe_id: str | None = None


@dataclass
class FakeShoppingList:
    id: str
    name: str
    recipe_ids: list[str] = field(default_factory=list)


@dataclass
class ScrapeResult:
    name: str
    ingredients: list[str]
    servings: int | None
    url: str
    calories: str | None = None
    protein: str | None = None


Handler = Callable[[httpx.Request], httpx.Response]


def slugify(name: str) -> str:
    return "-".join("".join(c if c.isalnum() else " " for c in name.lower()).split())


class FakeMealie:
    def __init__(
        self,
        base_url: str = "https://mealie.example.com",
        api_key: str = "test-api-key",
        version: str = "v2.8.0",
    ) -> None:
        self.base_url = base_url
        self.api_key = api_key
        self.version = version
        self.recipes: list[FakeRecipe] = []
        self.mealplans: list[FakeMealplan] = []
        self.shopping_lists: list[FakeShoppingList] = []
        self.requests: list[httpx.Request] = []
        self.writes: list[httpx.Request] = []
        self.pages: dict[str, ScrapeResult] = {}
        self.scrape_object_entries = False
        self._local_hosts: set[str] = set()
        self._failing_mealplans: set[tuple[dt.date, str]] = set()
        self._failing_deletes: set[str] = set()
        self._failing_details: dict[str, int] = {}
        self._failing_imports: dict[str, int] = {}
        self._malformed_list_entries = 0
        self._failing_requests: dict[tuple[str, str], int] = {}
        self._parses: dict[str, dict[str, object]] = {}
        self.foods: list[dict[str, str]] = []
        self.units: list[dict[str, str]] = []
        self._counter = 0
        self._refs = 0
        self._updates = 0
        self.transport = httpx.MockTransport(self.handle)
        self._routes: dict[tuple[str, str], Handler] = {
            ("GET", "/api/app/about"): self._about,
            ("GET", "/api/recipes"): self._list_recipes,
            ("GET", "/api/households/mealplans"): self._list_mealplans,
            ("POST", "/api/households/mealplans"): self._create_mealplan,
            ("POST", "/api/households/shopping/lists"): self._create_shopping_list,
            ("POST", "/api/recipes/test-scrape-url"): self._test_scrape,
            ("POST", "/api/recipes/create/url"): self._create_from_url,
            ("POST", "/api/parser/ingredients"): self._parse,
            ("GET", "/api/foods"): lambda _: self._list_named(self.foods),
            ("POST", "/api/foods"): lambda r: self._create_named(r, self.foods, "food"),
            ("GET", "/api/units"): lambda _: self._list_named(self.units),
            ("POST", "/api/units"): lambda r: self._create_named(r, self.units, "unit"),
        }

    # -- state helpers ---------------------------------------------------------------------

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter:08d}-0000-4000-8000-000000000000"

    def _next_entry_id(self) -> str:
        """Meal-plan entry ids are integers in real Mealie; held as digit strings here."""
        self._counter += 1
        return str(self._counter)

    def add_recipe(
        self,
        name: str,
        ingredients: list[str],
        servings: int | None = None,
        org_url: str | None = None,
        foods: dict[str, str] | None = None,
        tags: list[str] | None = None,
        categories: list[str] | None = None,
        calories: str | None = None,
        protein: str | None = None,
    ) -> FakeRecipe:
        recipe = FakeRecipe(
            id=self._next_id("rcp"),
            slug=slugify(name),
            name=name,
            ingredients=list(ingredients),
            servings=servings,
            org_url=org_url,
            foods=dict(foods or {}),
            tags=list(tags or []),
            categories=list(categories or []),
            calories=calories,
            protein=protein,
        )
        self.recipes.append(recipe)
        return recipe

    def update_recipe(
        self,
        recipe: FakeRecipe,
        *,
        ingredients: list[str] | None = None,
        servings: int | None = None,
        org_url: str | None = None,
        foods: dict[str, str] | None = None,
        tags: list[str] | None = None,
        categories: list[str] | None = None,
    ) -> None:
        """Change a recipe and bump its ``date_updated`` the way Mealie does."""
        if tags is not None:
            recipe.tags = list(tags)
        if categories is not None:
            recipe.categories = list(categories)
        if ingredients is not None:
            recipe.ingredients = list(ingredients)
            recipe.entries = None
        if servings is not None:
            recipe.servings = servings
        if org_url is not None:
            recipe.org_url = org_url
        if foods is not None:
            recipe.foods = dict(foods)
        self._touch(recipe)

    def _touch(self, recipe: FakeRecipe) -> None:
        self._updates += 1
        recipe.date_updated = f"2026-02-01T00:00:00.{self._updates:06d}+00:00"

    # -- parser, foods and units -----------------------------------------------------------

    def parse_as(
        self,
        line: str,
        *,
        quantity: float | None,
        unit: str | None,
        food: str | None,
        note: str,
    ) -> None:
        """Script the parser's result for ``line``; it names the unit and food, with no ids."""
        self._parses[line] = {
            "quantity": quantity,
            "unit": None if unit is None else {"name": unit},
            "food": None if food is None else {"name": food},
            "note": note,
        }

    def fail_request(self, method: str, path: str, status: int = 500) -> None:
        """Make every ``method`` request for ``path`` answer ``status``; nothing changes."""
        self._failing_requests[(method, path)] = status

    def fail_parser(self) -> None:
        self.fail_request("POST", "/api/parser/ingredients")

    def add_food(self, name: str) -> str:
        return self._add_named(self.foods, "food", name)["id"]

    def add_unit(self, name: str) -> str:
        return self._add_named(self.units, "unit", name)["id"]

    @property
    def food_names(self) -> list[str]:
        return [food["name"] for food in self.foods]

    @property
    def unit_names(self) -> list[str]:
        return [unit["name"] for unit in self.units]

    def ingredient_lines(self, recipe: FakeRecipe) -> list[FakeLine]:
        """The recipe's stored lines, in order."""
        return [
            FakeLine(
                quantity=float(str(entry.get("quantity") or 0)),
                unit=_entry_name(entry.get("unit")),
                food=_entry_name(entry.get("food")),
                note=str(entry.get("note") or ""),
            )
            for entry in self._entries(recipe)
        ]

    def _add_named(self, into: list[dict[str, str]], prefix: str, name: str) -> dict[str, str]:
        item = {"id": self._next_id(prefix), "name": name}
        into.append(item)
        return item

    @staticmethod
    def _list_named(items: list[dict[str, str]]) -> httpx.Response:
        return httpx.Response(200, json={"items": items, "total": len(items)})

    def _create_named(
        self, request: httpx.Request, into: list[dict[str, str]], prefix: str
    ) -> httpx.Response:
        name = self._json_body(request).get("name")
        if not isinstance(name, str) or not name:
            return httpx.Response(422, json={"detail": "name is required"})
        return httpx.Response(201, json=self._add_named(into, prefix, name))

    def _parse(self, request: httpx.Request) -> httpx.Response:
        body = self._json_body(request)
        lines = body.get("ingredients")
        if body.get("parser") != "nlp" or not isinstance(lines, list):
            raise UnexpectedRequestError(f"bad parser request: {body}")
        plain: dict[str, object] = {"quantity": 0, "unit": None, "food": None}
        return httpx.Response(
            200,
            json=[
                {"input": line, "ingredient": self._parses.get(line, {**plain, "note": line})}
                for line in lines
            ],
        )

    @staticmethod
    def _entries(recipe: FakeRecipe) -> list[dict[str, object]]:
        if recipe.entries is not None:
            return recipe.entries
        return [
            {
                "food": {"name": recipe.foods[text]} if text in recipe.foods else None,
                "note": text,
                "display": text,
                "originalText": text,
            }
            for text in recipe.ingredients
        ]

    def _patch_recipe(self, request: httpx.Request, slug: str) -> httpx.Response:
        body = self._json_body(request)
        if set(body) != {"recipeIngredient", "settings"}:
            raise UnexpectedRequestError(f"unexpected PATCH keys: {sorted(body)}")
        entries, settings = body["recipeIngredient"], body["settings"]
        if not isinstance(entries, list) or not isinstance(settings, dict):
            raise UnexpectedRequestError(f"bad PATCH body: {request.url}")
        recipe = next((r for r in self.recipes if r.slug == slug), None)
        if recipe is None:
            return httpx.Response(404, json={"detail": {"message": "Not found"}})
        recipe.entries = entries
        recipe.settings = settings
        self._touch(recipe)
        return httpx.Response(200, json={"slug": slug})

    def delete_recipe(self, recipe: FakeRecipe) -> None:
        self.recipes.remove(recipe)

    def add_mealplan(
        self,
        day: dt.date,
        recipe: FakeRecipe | None = None,
        title: str | None = None,
        entry_type: str = "dinner",
    ) -> FakeMealplan:
        entry = FakeMealplan(
            id=self._next_entry_id(),
            date=day,
            entry_type=entry_type,
            title=title,
            recipe_id=recipe.id if recipe is not None else None,
        )
        self.mealplans.append(entry)
        return entry

    def fail_mealplan_on(self, day: dt.date, meal: str) -> None:
        """Make the create call for this entry return 500 (used by the mealplan handler)."""
        self._failing_mealplans.add((day, meal))

    def clear_mealplan_failures(self) -> None:
        """Let every create call succeed again."""
        self._failing_mealplans.clear()

    def fail_delete_on(self, entry_id: str) -> None:
        """Make the delete call for this entry return 500 until ``allow_delete_on``."""
        self._failing_deletes.add(entry_id)

    def allow_delete_on(self, entry_id: str) -> None:
        self._failing_deletes.discard(entry_id)

    def add_malformed_list_entry(self) -> None:
        """Make the recipe list (never the detail) carry one entry with no id, slug or name."""
        self._malformed_list_entries += 1

    def fail_detail_on(self, slug: str, status: int = 500) -> None:
        """Make ``GET /api/recipes/{slug}`` answer ``status`` until ``allow_detail_on``."""
        self._failing_details[slug] = status

    def allow_detail_on(self, slug: str) -> None:
        self._failing_details.pop(slug, None)

    def fail_import_on(self, url: str, status: int = 500) -> None:
        """Make ``POST /api/recipes/create/url`` for ``url`` answer ``status``; nothing is made."""
        self._failing_imports[url] = status

    def should_fail_mealplan(self, day: dt.date, meal: str) -> bool:
        return (day, meal) in self._failing_mealplans

    # -- transport -------------------------------------------------------------------------

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != httpx.URL(self.base_url).host:
            raise httpx.ConnectError(f"cannot reach {request.url.host}", request=request)
        self.requests.append(request)
        read_only = ("test-scrape-url", "parser/ingredients")  # POSTs that change nothing
        if request.method != "GET" and not request.url.path.endswith(read_only):
            self.writes.append(request)
        public = request.method == "GET" and request.url.path == "/api/app/about"
        if not public and request.headers.get("Authorization") != f"Bearer {self.api_key}":
            # Like real Mealie, /api/app/about answers without a valid token.
            return httpx.Response(401, json={"detail": "Unauthorized"})
        failing = self._failing_requests.get((request.method, request.url.path))
        if failing is not None:
            return httpx.Response(failing, json={"detail": "failed"})
        handler = self._routes.get((request.method, request.url.path))
        if handler is None and request.method == "PATCH":
            slug = request.url.path.removeprefix("/api/recipes/")
            if request.url.path.startswith("/api/recipes/") and slug and "/" not in slug:
                return self._patch_recipe(request, slug)
        if handler is None and request.method == "GET":
            slug = request.url.path.removeprefix("/api/recipes/")
            if request.url.path.startswith("/api/recipes/") and slug and "/" not in slug:
                return self._get_recipe(slug)
        if handler is None and request.method == "POST":
            parts = request.url.path.split("/")
            # /api/households/shopping/lists/{list_id}/recipe/{recipe_id}
            if (
                len(parts) == 8
                and parts[:5] == ["", "api", "households", "shopping", "lists"]
                and parts[6] == "recipe"
                and parts[5]
                and parts[7]
            ):
                return self._add_recipe_to_list(parts[5], parts[7])
        if handler is None and request.method == "DELETE":
            parts = request.url.path.split("/")
            # /api/households/mealplans/{entry_id}
            if len(parts) == 5 and parts[:4] == ["", "api", "households", "mealplans"] and parts[4]:
                return self._delete_mealplan(parts[4])
        if handler is None:
            raise UnexpectedRequestError(f"unexpected request: {request.method} {request.url}")
        return handler(request)

    @staticmethod
    def _json_body(request: httpx.Request) -> dict[str, object]:
        try:
            body = json.loads(request.content)
        except ValueError as exc:
            raise UnexpectedRequestError(f"request body is not JSON: {request.url}") from exc
        if not isinstance(body, dict):
            raise UnexpectedRequestError(f"request body is not an object: {request.url}")
        return body

    def _create_mealplan(self, request: httpx.Request) -> httpx.Response:
        body = self._json_body(request)
        try:
            day = dt.date.fromisoformat(str(body.get("date")))
        except ValueError as exc:
            raise UnexpectedRequestError(f"bad mealplan date: {body.get('date')}") from exc
        entry_type = str(body.get("entryType", ""))
        recipe_id = body.get("recipeId")
        title = body.get("title")
        if self.should_fail_mealplan(day, entry_type):
            return httpx.Response(500, json={"detail": "Internal Server Error"})
        if not isinstance(recipe_id, str) and not isinstance(title, str):
            return httpx.Response(422, json={"detail": "recipeId or title is required"})
        if isinstance(recipe_id, str) and all(r.id != recipe_id for r in self.recipes):
            return httpx.Response(404, json={"detail": {"message": "Recipe not found"}})
        entry = FakeMealplan(
            id=self._next_entry_id(),
            date=day,
            entry_type=entry_type,
            title=title if isinstance(title, str) else None,
            recipe_id=recipe_id if isinstance(recipe_id, str) else None,
        )
        self.mealplans.append(entry)
        return httpx.Response(
            201,
            json={
                "id": int(entry.id),
                "date": day.isoformat(),
                "entryType": entry_type,
                "title": entry.title or "",
                "text": "",
                "recipeId": entry.recipe_id,
            },
        )

    def _delete_mealplan(self, entry_id: str) -> httpx.Response:
        if entry_id in self._failing_deletes:
            return httpx.Response(500, json={"detail": "Internal Server Error"})
        found = next((e for e in self.mealplans if e.id == entry_id), None)
        if found is None:
            return httpx.Response(404, json={"detail": {"message": "Not found"}})
        self.mealplans.remove(found)
        return httpx.Response(
            200,
            json={
                "id": int(found.id),
                "date": found.date.isoformat(),
                "entryType": found.entry_type,
                "title": found.title or "",
                "text": "",
                "recipeId": found.recipe_id,
            },
        )

    def _scrape_url(self, request: httpx.Request) -> str:
        url = self._json_body(request).get("url")
        if not isinstance(url, str):
            raise UnexpectedRequestError(f"request body has no url: {request.url}")
        return url

    @staticmethod
    def _scrape_failed() -> httpx.Response:
        return httpx.Response(
            400, json={"detail": {"message": "Recipe scraping failed", "error": True}}
        )

    def mark_local(self, host: str) -> None:
        """Treat ``host`` as a private address: both scrape calls answer 500 for it, as real
        Mealie v2.8.0 does (SSRF protection), before looking at ``pages``."""
        self._local_hosts.add(host)

    def _is_local(self, url: str) -> bool:
        return (urlsplit(url).hostname or "") in self._local_hosts

    @staticmethod
    def _local_refused() -> httpx.Response:
        return httpx.Response(500, json={"detail": "Internal Server Error"})

    def _test_scrape(self, request: httpx.Request) -> httpx.Response:
        url = self._scrape_url(request)
        if self._is_local(url):
            return self._local_refused()
        page = self.pages.get(url)
        if page is None:
            return self._scrape_failed()
        lines: list[object] = list(page.ingredients)
        if self.scrape_object_entries:
            lines = [
                {"food": None, "note": text, "display": text, "originalText": text}
                for text in page.ingredients
            ]
        body: dict[str, object] = {
            "name": page.name,
            "slug": slugify(page.name),
            "orgURL": page.url,
            "recipeIngredient": lines,
        }
        if page.servings is not None:
            body["recipeYield"] = f"{page.servings} servings"
        if page.calories is not None or page.protein is not None:
            body["nutrition"] = {"calories": page.calories, "proteinContent": page.protein}
        return httpx.Response(200, content=json.dumps(body))

    def _create_from_url(self, request: httpx.Request) -> httpx.Response:
        url = self._scrape_url(request)
        if url in self._failing_imports:
            return httpx.Response(self._failing_imports[url], json={"detail": "failed"})
        if self._is_local(url):
            return self._local_refused()
        page = self.pages.get(url)
        if page is None or not page.name.strip():
            return self._scrape_failed()
        if any(r.org_url == url for r in self.recipes):
            return httpx.Response(409, json={"detail": {"message": "Recipe already exists"}})
        recipe = self.add_recipe(
            page.name,
            page.ingredients,
            page.servings,
            org_url=url,
            calories=page.calories,
            protein=page.protein,
        )
        base = recipe.slug
        suffix = 0
        while any(r.slug == recipe.slug for r in self.recipes if r is not recipe):
            suffix += 1
            recipe.slug = f"{base}-{suffix}"
        recipe.entries = [
            {
                "referenceId": self._next_ref(),
                "title": None,
                "quantity": 0,
                "unit": None,
                "food": None,
                "note": text,
                "display": text,
                "originalText": "",
            }
            for text in page.ingredients
        ]
        return httpx.Response(201, json=recipe.slug)

    def _next_ref(self) -> str:
        """Line ids have their own counter, so recipe ids stay predictable."""
        self._refs += 1
        return f"ref-{self._refs:08d}-0000-4000-8000-000000000000"

    def _create_shopping_list(self, request: httpx.Request) -> httpx.Response:
        name = self._json_body(request).get("name")
        if not isinstance(name, str) or not name:
            return httpx.Response(422, json={"detail": "name is required"})
        created = FakeShoppingList(id=self._next_id("lst"), name=name)
        self.shopping_lists.append(created)
        return httpx.Response(201, json={"id": created.id, "name": created.name})

    def _add_recipe_to_list(self, list_id: str, recipe_id: str) -> httpx.Response:
        found = next((s for s in self.shopping_lists if s.id == list_id), None)
        if found is None or all(r.id != recipe_id for r in self.recipes):
            return httpx.Response(404, json={"detail": {"message": "Not found"}})
        found.recipe_ids.append(recipe_id)
        return httpx.Response(200, json={"id": found.id, "name": found.name})

    @staticmethod
    def _named(names: list[str]) -> list[dict[str, str]]:
        return [{"name": name, "slug": slugify(name)} for name in names]

    def _about(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=json.dumps({"version": self.version}))

    def _list_recipes(self, request: httpx.Request) -> httpx.Response:
        per_page = max(1, int(request.url.params.get("perPage", "50")))
        page = max(1, int(request.url.params.get("page", "1")))
        start = (page - 1) * per_page
        items = [
            {
                "id": r.id,
                "slug": r.slug,
                "name": r.name,
                "dateUpdated": r.date_updated,
                "recipeServings": float(r.servings) if r.servings is not None else 0.0,
                "orgURL": r.org_url or "",
                "tags": self._named(r.tags),
                "recipeCategory": self._named(r.categories),
            }
            for r in self.recipes[start : start + per_page]
        ]
        if page == 1:
            items.extend(
                {"id": None, "slug": "", "name": None} for _ in range(self._malformed_list_entries)
            )
        body = {
            "page": page,
            "per_page": per_page,
            "total": len(self.recipes),
            "total_pages": -(-len(self.recipes) // per_page),
            "items": items,
        }
        return httpx.Response(200, content=json.dumps(body))

    def _list_mealplans(self, request: httpx.Request) -> httpx.Response:
        params = request.url.params
        try:
            first = dt.date.fromisoformat(params["start_date"])
            last = dt.date.fromisoformat(params["end_date"])
        except (KeyError, ValueError) as exc:
            raise UnexpectedRequestError(f"bad mealplan date range: {request.url}") from exc
        per_page = max(1, int(params.get("perPage", "50")))
        page = max(1, int(params.get("page", "1")))
        found = sorted((e for e in self.mealplans if first <= e.date <= last), key=lambda e: e.date)
        start = (page - 1) * per_page
        items = [
            {
                "id": int(e.id),
                "date": e.date.isoformat(),
                "entryType": e.entry_type,
                "title": e.title or "",
                "text": "",
                "recipeId": e.recipe_id,
            }
            for e in found[start : start + per_page]
        ]
        body = {
            "page": page,
            "per_page": per_page,
            "total": len(found),
            "total_pages": -(-len(found) // per_page),
            "items": items,
        }
        return httpx.Response(200, content=json.dumps(body))

    def _get_recipe(self, slug: str) -> httpx.Response:
        if slug in self._failing_details:
            return httpx.Response(self._failing_details[slug], json={"detail": "failed"})
        recipe = next((r for r in self.recipes if r.slug == slug), None)
        if recipe is None:
            return httpx.Response(404, json={"detail": {"message": "Not found"}})
        body = {
            "id": recipe.id,
            "slug": recipe.slug,
            "name": recipe.name,
            "dateUpdated": recipe.date_updated.replace("+00:00", "Z"),
            "recipeServings": float(recipe.servings) if recipe.servings is not None else 0.0,
            "orgURL": recipe.org_url or "",
            "tags": self._named(recipe.tags),
            "recipeCategory": self._named(recipe.categories),
            "recipeIngredient": self._entries(recipe),
            "settings": recipe.settings,
            "nutrition": {"calories": recipe.calories, "proteinContent": recipe.protein},
        }
        return httpx.Response(200, content=json.dumps(body))
