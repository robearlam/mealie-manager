"""Recipe library: keep the local cache in step with Mealie (F03, ADR-004)."""

import logging
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieApiError, MealieClient, MealieError
from mealie_manager.db.repositories import ClassificationRepository, RecipeCacheRepository
from mealie_manager.domain.ingredients import ingredient_keys
from mealie_manager.domain.levels import mealie_levels, stored_levels
from mealie_manager.domain.models import Recipe, RecipeDetail, RecipeSummary
from mealie_manager.messages import MEALIE_NOT_CONNECTED

DETAIL_WORKERS = 8

logger = logging.getLogger(__name__)


class MealieNotConnectedError(MealieError):
    """No usable Mealie connection is saved; its message is the text shown to the user."""


class LibraryService:
    """Read the Mealie library into ``recipe_cache``, fetching detail only for changes."""

    def __init__(self, session: Session, client: MealieClient | None) -> None:
        self._session = session
        self._client = client
        self._cache = RecipeCacheRepository(session)
        self._classifications = ClassificationRepository(session)
        self.problems: tuple[str, ...] = ()
        self.detail_failed = False

    def refresh(self, full_detail: bool = False) -> tuple[Recipe, ...]:
        """Sync the cache with Mealie and return it (F03).

        Nothing is committed until every call has succeeded, so a failure keeps the old cache.
        A recipe Mealie cannot describe is skipped and named in ``problems``; an auth or
        unreachable error still fails the whole refresh. ``full_detail`` reads every recipe's
        detail, changed or not; ``detail_failed`` says whether any detail read failed.
        """
        self.problems = ()
        self.detail_failed = False
        detail_failed = False
        client = self._client
        if client is None:
            raise MealieNotConnectedError(MEALIE_NOT_CONNECTED)
        problems: list[str] = []
        summaries, skipped = self._list_all(client)
        if skipped:
            problems.append(f"Skipped {skipped} recipe(s) the list could not read")
        cached = {row.mealie_id: row.date_updated for row in self._cache.all()}
        changed = list(summaries) if full_detail else self._changed(summaries, cached)
        with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as pool:
            details = list(pool.map(lambda item: self._fetch_detail(client, item), changed))
        for item, detail in zip(changed, details, strict=True):
            if isinstance(detail, MealieApiError):
                problems.append(f"Skipped {item.name}: Mealie returned an error ({detail.status})")
                detail_failed = True
                continue
            self._store(item.id, detail, item.date_updated)
        present = {item.id for item in summaries}
        self._cache.delete_missing(present)
        self._classifications.delete_missing_recipes(present)
        self._session.commit()
        for problem in problems:
            logger.warning("Library refresh: %s", problem)
        self.problems = tuple(problems)
        self.detail_failed = detail_failed
        return self.cached()

    def add(self, detail: RecipeDetail) -> None:
        """Put one recipe into the cache; the caller commits (F07)."""
        self._store(detail.id, detail, detail.date_updated)

    def _store(self, mealie_id: str, detail: RecipeDetail, date_updated: str | None) -> None:
        """Cache one recipe; only the levels of its nutrition figures are kept (ADR-029)."""
        levels = mealie_levels(detail.nutrition.calories, detail.nutrition.protein)
        self._cache.upsert(
            mealie_id=mealie_id,
            slug=detail.slug,
            name=detail.name,
            servings=detail.servings,
            org_url=detail.org_url,
            date_updated=date_updated,
            ingredient_keys=ingredient_keys(detail.ingredients),
            tags=detail.tags,
            calorie_level=None if levels.calorie is None else levels.calorie.level.value,
            protein_level=None if levels.protein is None else levels.protein.level.value,
        )

    def cached(self) -> tuple[Recipe, ...]:
        """The cached library as planner input."""
        return tuple(
            Recipe(
                id=row.mealie_id,
                slug=row.slug,
                name=row.name,
                servings=row.servings,
                org_url=row.org_url,
                ingredient_keys=frozenset(row.ingredient_keys),
                tags=frozenset(row.tags),
                levels=stored_levels(row.calorie_level, row.protein_level),
            )
            for row in self._cache.all()
        )

    @staticmethod
    def _changed(
        summaries: list[RecipeSummary], cached: dict[str, str | None]
    ) -> list[RecipeSummary]:
        """Summaries that are new or whose ``date_updated`` differs from the cached one."""
        return [
            item
            for item in summaries
            if item.id not in cached
            or item.date_updated is None
            or cached[item.id] != item.date_updated
        ]

    @staticmethod
    def _fetch_detail(client: MealieClient, item: RecipeSummary) -> RecipeDetail | MealieApiError:
        """One recipe's detail, or the API error that made it unreadable (others propagate)."""
        try:
            return client.get_recipe(item.slug)
        except MealieApiError as exc:
            return exc

    @staticmethod
    def _list_all(client: MealieClient) -> tuple[list[RecipeSummary], int]:
        found: dict[str, RecipeSummary] = {}
        skipped = 0
        page_number = 1
        while True:
            page = client.list_recipes(page_number)
            skipped += page.skipped
            for item in page.items:
                found[item.id] = item
            if page_number >= page.total_pages:
                return list(found.values()), skipped
            page_number += 1
