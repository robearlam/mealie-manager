"""Write a plan to Mealie: meal-plan entries and a shopping list (F10, F09)."""

import datetime as dt
from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient, MealieError
from mealie_manager.clock import Clock
from mealie_manager.db.models import PlanSlot
from mealie_manager.db.repositories import PlanRepository
from mealie_manager.domain.models import PlanStatus, SaveStatus, SlotKind
from mealie_manager.domain.shopping import shopping_list_name

MISSING_NAME = "Missing recipe name"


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


def _writable(row: PlanSlot) -> bool:
    kinds = (SlotKind.RECIPE.value, SlotKind.LEFTOVER.value)
    return row.kind in kinds and row.mealie_recipe_id is not None


class SaveService:
    """Save a plan's recipe and leftover slots to Mealie without rollback (F10)."""

    def __init__(self, session: Session, client: MealieClient, clock: Clock | None = None) -> None:
        self._session = session
        self._client = client
        self._clock = clock
        self._plans = PlanRepository(session)

    def _write_slot(self, row: PlanSlot) -> str | None:
        """Write one entry; return None on success or the failure's user message."""
        if row.kind == SlotKind.LEFTOVER.value and not row.recipe_name:
            return MISSING_NAME
        try:
            if row.kind == SlotKind.LEFTOVER.value:
                title = f"Leftovers: {row.recipe_name}"
                self._client.create_mealplan_entry(row.date, row.meal, title=title)
            else:
                self._client.create_mealplan_entry(
                    row.date, row.meal, recipe_id=row.mealie_recipe_id
                )
        except MealieError as exc:
            return exc.user_message
        return None

    def _write_list(self, name: str, recipe_ids: list[str]) -> str | None:
        """Create the list and add each recipe once; return the first failure message."""
        try:
            created = self._client.create_shopping_list(name)
        except MealieError as exc:
            return exc.user_message
        error: str | None = None
        for recipe_id in recipe_ids:
            try:
                self._client.add_recipe_to_list(created.id, recipe_id)
            except MealieError as exc:
                error = error or exc.user_message
        return error

    def save(self, plan_id: int) -> SaveOutcome | None:
        """Write the plan; None when it does not exist (F10)."""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        already_saved = plan.status != PlanStatus.DRAFT.value
        rows = [row for row in self._plans.slots(plan_id) if _writable(row)]
        if not rows:
            return SaveOutcome(plan.status, (), None, None, 0, 0, True, already_saved)
        results: list[SlotSaveResult] = []
        cooked: list[str] = []
        for row in rows:
            error = self._write_slot(row)
            status = SaveStatus.FAILED if error else SaveStatus.SAVED
            self._plans.set_slot_result(row.id, status.value, error)
            self._session.commit()
            results.append(SlotSaveResult(row.date, row.meal, status.value, error))
            recipe_id = row.mealie_recipe_id
            if (
                error is None
                and row.kind == SlotKind.RECIPE.value
                and recipe_id is not None
                and recipe_id not in cooked
            ):
                cooked.append(recipe_id)
        end = plan.start_date + dt.timedelta(days=plan.days - 1)
        name = shopping_list_name(plan.start_date, end)
        list_error = self._write_list(name, cooked)
        failed = sum(1 for result in results if result.status == SaveStatus.FAILED.value)
        clean = failed == 0 and list_error is None
        final = PlanStatus.SAVED if clean else PlanStatus.PARTIAL
        self._plans.set_status(plan_id, final.value)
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
        )
