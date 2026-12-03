"""Write a plan to Mealie: meal-plan entries and a shopping list (F10, F09).

A save is idempotent: only slots that failed or changed are written, entries that no longer
match a slot are deleted first, and the shopping list is created once per plan. Each recipe
added to the list is recorded, so a missed one is retried and none is added twice (ADR-018).
"""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient, MealieError
from mealie_manager.db.models import Plan, PlanSlot
from mealie_manager.db.repositories import PlanRepository
from mealie_manager.domain.models import PlanStatus, SaveStatus, SlotKind
from mealie_manager.domain.shopping import shopping_list_name

MISSING_NAME = "Missing recipe name"
STALE_LEFT = "The earlier entry is still in Mealie — {error}"

type SlotKey = tuple[dt.date, str]


@dataclass(frozen=True, slots=True)
class SlotSaveResult:
    date: dt.date
    meal: str
    status: str
    error: str | None


@dataclass(frozen=True, slots=True)
class SaveOutcome:
    plan_status: str
    results: tuple[SlotSaveResult, ...]
    list_name: str | None
    list_error: str | None
    saved: int
    failed: int
    nothing_to_save: bool
    already_saved: bool = False
    nothing_new: bool = False
    skipped: int = 0
    removed: int = 0


def _writable(row: PlanSlot) -> bool:
    """Rows that become a Mealie entry: recipe or leftover slots that carry a recipe id."""
    kinds = (SlotKind.RECIPE.value, SlotKind.LEFTOVER.value)
    return row.kind in kinds and row.mealie_recipe_id is not None


def _problem(row: PlanSlot) -> str | None:
    """Why a writable row cannot be saved (a leftover without a name), else None."""
    if row.kind == SlotKind.LEFTOVER.value and not row.recipe_name:
        return MISSING_NAME
    return None


class SaveService:
    """Save a plan's recipe and leftover slots to Mealie without rollback (F10)."""

    def __init__(self, session: Session, client: MealieClient) -> None:
        self._session = session
        self._client = client
        self._plans = PlanRepository(session)

    def _write_slot(self, row: PlanSlot) -> tuple[str | None, str | None]:
        """Write one entry; return ``(entry id, None)`` or ``(None, failure message)``."""
        problem = _problem(row)
        if problem is not None:
            return None, problem
        try:
            if row.kind == SlotKind.LEFTOVER.value:
                title = f"Leftovers: {row.recipe_name}"
                entry_id = self._client.create_mealplan_entry(row.date, row.meal, title=title)
            else:
                entry_id = self._client.create_mealplan_entry(
                    row.date, row.meal, recipe_id=row.mealie_recipe_id
                )
        except MealieError as exc:
            return None, exc.user_message
        return entry_id, None

    def _delete_stale(self, plan_id: int) -> tuple[dict[SlotKey, str], int]:
        """Delete entries that match no slot; return failures by slot and the count removed."""
        blocked: dict[SlotKey, str] = {}
        removed = 0
        for item in self._plans.stale_entries(plan_id):
            try:
                self._client.delete_mealplan_entry(item["id"])
            except MealieError as exc:
                key = (dt.date.fromisoformat(item["date"]), item["meal"])
                blocked.setdefault(key, STALE_LEFT.format(error=exc.user_message))
                continue
            self._plans.drop_stale(plan_id, item["id"])
            self._session.commit()
            removed += 1
        return blocked, removed

    def _write_pending(
        self, pending: list[PlanSlot], blocked: dict[SlotKey, str]
    ) -> list[SlotSaveResult]:
        """Write each pending row; return the results."""
        results: list[SlotSaveResult] = []
        for row in pending:
            day, meal = row.date, row.meal
            entry_id: str | None = None
            error: str | None = blocked.get((day, meal))
            if error is None:
                entry_id, error = self._write_slot(row)
            status = SaveStatus.FAILED if error else SaveStatus.SAVED
            self._plans.set_slot_result(row.id, status.value, error, entry_id)
            self._session.commit()
            results.append(SlotSaveResult(day, meal, status.value, error))
        return results

    def _recipes_to_add(self, plan: Plan, rows: list[PlanSlot]) -> list[str]:
        """Saved recipe ids not yet on the plan's list, in slot order, without duplicates."""
        kind, saved = SlotKind.RECIPE.value, SaveStatus.SAVED.value
        unique: list[str] = []
        for row in rows:
            recipe_id = row.mealie_recipe_id
            if row.kind != kind or row.save_status != saved or recipe_id is None:
                continue
            if recipe_id not in plan.listed_recipe_ids and recipe_id not in unique:
                unique.append(recipe_id)
        return unique

    def _update_list(self, plan: Plan, recipe_ids: list[str]) -> tuple[str, str | None]:
        """Create the plan's list once, then add recipes; return ``(name, first failure)``."""
        end = plan.start_date + dt.timedelta(days=plan.days - 1)
        name = shopping_list_name(plan.start_date, end)
        list_id = plan.mealie_list_id
        if list_id is None:
            try:
                list_id = self._client.create_shopping_list(name).id
            except MealieError as exc:
                return name, exc.user_message
            self._plans.set_list_id(plan.id, list_id)
            self._session.commit()
        error: str | None = None
        for recipe_id in recipe_ids:
            try:
                self._client.add_recipe_to_list(list_id, recipe_id)
            except MealieError as exc:
                error = error or exc.user_message
                continue
            self._plans.add_listed_recipe(plan.id, recipe_id)
            self._session.commit()
        return name, error

    def save(self, plan_id: int) -> SaveOutcome | None:
        """Write what is new or changed; None when the plan does not exist (F10)."""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        already_saved = plan.status != PlanStatus.DRAFT.value
        rows = [row for row in self._plans.slots(plan_id) if _writable(row)]
        stale = self._plans.stale_entries(plan_id)
        if not rows and not stale:
            return SaveOutcome(plan.status, (), None, None, 0, 0, True, already_saved)
        pending = [row for row in rows if row.save_status != SaveStatus.SAVED.value]
        if not pending and not stale and not self._recipes_to_add(plan, rows):
            done = PlanStatus.SAVED.value
            self._plans.set_status(plan_id, done)
            self._session.commit()
            return SaveOutcome(done, (), None, None, 0, 0, False, already_saved, True, len(rows))
        blocked, removed = self._delete_stale(plan_id)
        results = self._write_pending(pending, blocked)
        pending_keys = {(row.date, row.meal) for row in pending}
        for (day, meal), error in blocked.items():
            if (day, meal) not in pending_keys:
                results.append(SlotSaveResult(day, meal, SaveStatus.FAILED.value, error))
        skipped = len(rows) - len(pending)
        return self._finish(plan, rows, results, (removed, skipped), already_saved)

    def _finish(
        self,
        plan: Plan,
        rows: list[PlanSlot],
        results: list[SlotSaveResult],
        counts: tuple[int, int],
        already_saved: bool,
    ) -> SaveOutcome:
        """Update the shopping list, store the plan status and build the outcome."""
        name: str | None = None
        list_error: str | None = None
        recipe_ids = self._recipes_to_add(plan, rows)
        if recipe_ids:
            name, list_error = self._update_list(plan, recipe_ids)
        failed = sum(1 for result in results if result.status == SaveStatus.FAILED.value)
        unsaved = any(row.save_status != SaveStatus.SAVED.value for row in rows)
        stale_left = self._plans.stale_entries(plan.id)
        clean = not unsaved and not stale_left and not self._recipes_to_add(plan, rows)
        final = PlanStatus.SAVED if clean else PlanStatus.PARTIAL
        self._plans.set_status(plan.id, final.value)
        self._session.commit()
        return SaveOutcome(
            final.value,
            tuple(results),
            name,
            list_error,
            len(results) - failed,
            failed,
            False,
            already_saved,
            False,
            counts[1],
            counts[0],
        )
