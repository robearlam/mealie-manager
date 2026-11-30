"""Repositories: the only place that builds SQLAlchemy queries."""

import datetime as dt
from collections.abc import Collection, Sequence

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from mealie_manager.db.models import AppSettings, Plan, PlanSlot, RecipeCache
from mealie_manager.domain.models import MEAL_ORDER, PlanStatus, SaveStatus, SlotKind
from mealie_manager.domain.planner import PlannedSlot

SETTINGS_ID = 1
_MEAL_RANK = {meal.value: rank for rank, meal in enumerate(MEAL_ORDER)}


class RecipeCacheRepository:
    """Access to the ``recipe_cache`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def all(self) -> Sequence[RecipeCache]:
        return self._session.scalars(select(RecipeCache).order_by(RecipeCache.name)).all()

    def upsert(
        self,
        *,
        mealie_id: str,
        slug: str,
        name: str,
        servings: int | None,
        org_url: str | None,
        date_updated: str | None,
        ingredient_keys: Collection[str],
    ) -> None:
        self._session.merge(
            RecipeCache(
                mealie_id=mealie_id,
                slug=slug,
                name=name,
                servings=servings,
                org_url=org_url,
                date_updated=date_updated,
                ingredient_keys=sorted(ingredient_keys),
            )
        )

    def delete_missing(self, keep_ids: Collection[str]) -> None:
        """Remove cached recipes whose id is not in ``keep_ids``."""
        keep = set(keep_ids)
        stale = [row.mealie_id for row in self.all() if row.mealie_id not in keep]
        if stale:
            self._session.execute(delete(RecipeCache).where(RecipeCache.mealie_id.in_(stale)))


class PlanRepository:
    """Access to ``plans`` and ``plan_slots``."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        *,
        created_at: dt.datetime,
        start: dt.date,
        days: int,
        people: int,
        meals: list[str],
        leftovers: str,
        seed: int,
        slots: Sequence[PlannedSlot],
    ) -> int:
        """Store a draft plan with one slot per entry of ``slots``; return its id."""
        plan = Plan(
            created_at=created_at,
            start_date=start,
            days=days,
            people=people,
            meals=meals,
            leftovers=leftovers,
            seed=seed,
            status=PlanStatus.DRAFT.value,
        )
        self._session.add(plan)
        self._session.flush()
        rows = [
            PlanSlot(
                plan_id=plan.id,
                date=planned.slot.date,
                meal=planned.slot.meal.value,
                kind=(SlotKind.EMPTY if planned.recipe is None else planned.kind).value,
                mealie_recipe_id=None if planned.recipe is None else planned.recipe.id,
                recipe_name=None if planned.recipe is None else planned.recipe.name,
                save_status=SaveStatus.PENDING.value,
            )
            for planned in slots
        ]
        self._session.add_all(rows)
        self._session.flush()
        pairs = list(zip(slots, rows, strict=True))
        by_slot = {(planned.slot.date, planned.slot.meal): row for planned, row in pairs}
        for planned, row in pairs:
            if planned.leftover_of is not None:
                origin = by_slot[(planned.leftover_of.date, planned.leftover_of.meal)]
                row.leftover_of_slot_id = origin.id
        self._session.flush()
        return plan.id

    def get(self, plan_id: int) -> Plan | None:
        return self._session.get(Plan, plan_id)

    def slots(self, plan_id: int) -> list[PlanSlot]:
        """The plan's slots by date, then breakfast, lunch, dinner, then id."""
        rows = self._session.scalars(select(PlanSlot).where(PlanSlot.plan_id == plan_id)).all()
        return sorted(rows, key=lambda row: (row.date, _MEAL_RANK.get(row.meal, 99), row.id))

    def set_slot_result(self, slot_id: int, status: str, error: str | None) -> None:
        """Store the outcome of the latest save attempt for one slot."""
        self._session.execute(
            update(PlanSlot)
            .where(PlanSlot.id == slot_id)
            .values(save_status=status, save_error=error)
        )

    def set_status(self, plan_id: int, status: str) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(status=status))


class SettingsRepository:
    """Access to the single ``app_settings`` row."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> AppSettings:
        row = self._session.scalars(select(AppSettings).where(AppSettings.id == SETTINGS_ID)).one()
        self._session.refresh(row)
        return row

    def set_initial_password_hash(self, password_hash: str) -> bool:
        """Store the hash only if none exists yet; return whether a row changed."""
        result = self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID, AppSettings.admin_password_hash.is_(None))
            .values(admin_password_hash=password_hash)
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]  # CursorResult has rowcount

    def set_mealie_connection(self, base_url: str, api_key_enc: str) -> None:
        """Store the Mealie base URL and the encrypted API key."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(mealie_base_url=base_url, mealie_api_key_enc=api_key_enc)
        )

    def set_planning(
        self, no_repeat_days: int, suggestion_count: int, staples: Sequence[str]
    ) -> None:
        """Store the planning settings; ``staples`` is saved as a JSON list."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(
                no_repeat_days=no_repeat_days,
                suggestion_count=suggestion_count,
                staples=list(staples),
            )
        )

    def replace_password_hash(self, password_hash: str) -> None:
        """Set a new hash and bump the version so older sessions stop working."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(
                admin_password_hash=password_hash,
                password_version=AppSettings.password_version + 1,
            )
        )
