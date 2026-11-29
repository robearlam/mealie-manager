"""Recipe library: keep the local cache in step with Mealie (F03, ADR-004)."""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient, MealieError
from mealie_manager.db.repositories import RecipeCacheRepository
from mealie_manager.domain.ingredients import ingredient_keys
from mealie_manager.domain.models import Recipe, RecipeSummary
from mealie_manager.web.messages import MEALIE_NOT_CONNECTED

DETAIL_WORKERS = 8


class MealieNotConnectedError(MealieError):
    """No usable Mealie connection is saved."""

    @property
    def user_message(self) -> str:
        return MEALIE_NOT_CONNECTED


class LibraryService:
    """Read the Mealie library into ``recipe_cache``, fetching detail only for changes."""

    def __init__(self, session: Session, client: MealieClient | None) -> None:
        self._session = session
        self._client = client
        self._cache = RecipeCacheRepository(session)

    def refresh(self) -> tuple[Recipe, ...]:
        """Sync the cache with Mealie and return it (F03).

        Nothing is committed until every call has succeeded, so a failure keeps the old cache.
        """
        client = self._client
        if client is None:
            raise MealieNotConnectedError(MEALIE_NOT_CONNECTED)
        summaries = self._list_all(client)
        cached = {row.mealie_id: row.date_updated for row in self._cache.all()}
        changed = [
            item
            for item in summaries
            if item.id not in cached
            or item.date_updated is None
            or cached[item.id] != item.date_updated
        ]
        with ThreadPoolExecutor(max_workers=DETAIL_WORKERS) as pool:
            details = list(pool.map(lambda item: client.get_recipe(item.slug), changed))
        for item, detail in zip(changed, details, strict=True):
            self._cache.upsert(
                mealie_id=item.id,
                slug=detail.slug,
                name=detail.name,
                servings=detail.servings,
                org_url=detail.org_url,
                date_updated=item.date_updated,
                ingredient_keys=ingredient_keys(detail.ingredients),
            )
        self._cache.delete_missing({item.id for item in summaries})
        self._session.commit()
        return self.cached()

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
            )
            for row in self._cache.all()
        )

    @staticmethod
    def _list_all(client: MealieClient) -> list[RecipeSummary]:
        found: dict[str, RecipeSummary] = {}
        page_number = 1
        while True:
            page = client.list_recipes(page_number)
            for item in page.items:
                found[item.id] = item
            if page_number >= page.total_pages:
                return list(found.values())
            page_number += 1
