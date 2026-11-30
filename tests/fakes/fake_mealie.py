"""In-memory fake of the Mealie v2 API behind an ``httpx.MockTransport``.

Registered so far: ``GET /api/app/about`` (T001), ``GET /api/recipes`` with pagination (T003),
``GET /api/recipes/{slug}`` (T004) and ``GET /api/households/mealplans`` with an inclusive
``start_date``/``end_date`` filter and pagination (T006). The task that adds a ``MealieClient``
method adds the matching handler here, together with its contract test.
"""

import datetime as dt
import json
from collections.abc import Callable
from dataclasses import dataclass, field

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
    date_updated: str = "2026-01-01T00:00:00Z"
    foods: dict[str, str] = field(default_factory=dict)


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
        self._failing_mealplans: set[tuple[dt.date, str]] = set()
        self._counter = 0
        self._updates = 0
        self.transport = httpx.MockTransport(self.handle)
        self._routes: dict[tuple[str, str], Handler] = {
            ("GET", "/api/app/about"): self._about,
            ("GET", "/api/recipes"): self._list_recipes,
            ("GET", "/api/households/mealplans"): self._list_mealplans,
        }

    # -- state helpers ---------------------------------------------------------------------

    def _next_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}-{self._counter:08d}-0000-4000-8000-000000000000"

    def add_recipe(
        self,
        name: str,
        ingredients: list[str],
        servings: int | None = None,
        org_url: str | None = None,
        foods: dict[str, str] | None = None,
    ) -> FakeRecipe:
        recipe = FakeRecipe(
            id=self._next_id("rcp"),
            slug=slugify(name),
            name=name,
            ingredients=list(ingredients),
            servings=servings,
            org_url=org_url,
            foods=dict(foods or {}),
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
    ) -> None:
        """Change a recipe and bump its ``date_updated`` the way Mealie does."""
        if ingredients is not None:
            recipe.ingredients = list(ingredients)
        if servings is not None:
            recipe.servings = servings
        if org_url is not None:
            recipe.org_url = org_url
        if foods is not None:
            recipe.foods = dict(foods)
        self._updates += 1
        recipe.date_updated = f"2026-02-01T00:00:00.{self._updates:06d}Z"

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
            id=self._next_id("mpl"),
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

    def should_fail_mealplan(self, day: dt.date, meal: str) -> bool:
        return (day, meal) in self._failing_mealplans

    # -- transport -------------------------------------------------------------------------

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host != httpx.URL(self.base_url).host:
            raise httpx.ConnectError(f"cannot reach {request.url.host}", request=request)
        self.requests.append(request)
        if request.method != "GET" and not request.url.path.endswith("test-scrape-url"):
            self.writes.append(request)
        if request.headers.get("Authorization") != f"Bearer {self.api_key}":
            return httpx.Response(401, json={"detail": "Unauthorized"})
        handler = self._routes.get((request.method, request.url.path))
        if handler is None and request.method == "GET":
            slug = request.url.path.removeprefix("/api/recipes/")
            if request.url.path.startswith("/api/recipes/") and slug and "/" not in slug:
                return self._get_recipe(slug)
        if handler is None:
            raise UnexpectedRequestError(f"unexpected request: {request.method} {request.url}")
        return handler(request)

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
                "recipeServings": r.servings if r.servings is not None else 0,
                "orgURL": r.org_url or "",
            }
            for r in self.recipes[start : start + per_page]
        ]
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
                "id": e.id,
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
        recipe = next((r for r in self.recipes if r.slug == slug), None)
        if recipe is None:
            return httpx.Response(404, json={"detail": {"message": "Not found"}})
        body = {
            "id": recipe.id,
            "slug": recipe.slug,
            "name": recipe.name,
            "dateUpdated": recipe.date_updated,
            "recipeServings": recipe.servings if recipe.servings is not None else 0,
            "orgURL": recipe.org_url or "",
            "recipeIngredient": [
                {
                    "food": {"name": recipe.foods[text]} if text in recipe.foods else None,
                    "note": text,
                    "display": text,
                    "originalText": text,
                }
                for text in recipe.ingredients
            ],
        }
        return httpx.Response(200, content=json.dumps(body))
