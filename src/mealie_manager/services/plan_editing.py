"""Editing a generated plan: swap options, swap and clear (F10). Never writes to Mealie."""

import datetime as dt
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.db.models import Plan, PlanSlot
from mealie_manager.db.repositories import PlanRepository, SettingsRepository, stored_counted
from mealie_manager.domain.edits import (
    SlotState,
    apply_clear,
    apply_swap,
    recompute_leftovers,
)
from mealie_manager.domain.ingredients import resolve, staple_set
from mealie_manager.domain.levels import Preference, preference_points
from mealie_manager.domain.mealfit import meal_fits
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.reuse import name_weights, reuse_with_each
from mealie_manager.domain.variety import swap_options
from mealie_manager.services.classification import (
    ClassificationResult,
    ClassificationService,
    with_ai_levels,
)
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import history_for


@dataclass(frozen=True, slots=True)
class SlotOptions:
    """The recipes the variety rule allows in one slot."""

    slot_id: int
    recipes: tuple[Recipe, ...]


class SwapResult(StrEnum):
    NOT_FOUND = "not_found"
    NOT_ALLOWED = "not_allowed"
    DONE = "done"


class PlanEditService:
    """Swap or clear one slot, then recompute leftovers in one forward pass (F10)."""

    def __init__(
        self,
        session: Session,
        library: LibraryService,
        client: MealieClient | None,
        *,
        classification: ClassificationService | None = None,
    ) -> None:
        self._session = session
        self._library = library
        self._client = client
        self._classification = classification
        self._plans = PlanRepository(session)
        self._settings = SettingsRepository(session)

    def _states(self, plan_id: int) -> tuple[SlotState, ...]:
        rows = self._plans.slots(plan_id)
        by_id = {row.id: row for row in rows}
        return tuple(
            SlotState(
                row.date,
                row.meal,
                SlotKind(row.kind),
                row.mealie_recipe_id,
                row.recipe_name,
                None
                if row.leftover_of_slot_id is None or row.leftover_of_slot_id not in by_id
                else (by_id[row.leftover_of_slot_id].date, by_id[row.leftover_of_slot_id].meal),
            )
            for row in rows
        )

    def _allowed(self, plan: Plan, slot: PlanSlot) -> tuple[Recipe, ...]:
        no_repeat_days = self._settings.get().no_repeat_days
        history = history_for(self._client, plan.start_date, no_repeat_days)
        plan_cooks: dict[str, list[dt.date]] = {}
        for row in self._plans.slots(plan.id):
            if row.id != slot.id and row.kind == SlotKind.RECIPE.value and row.mealie_recipe_id:
                plan_cooks.setdefault(row.mealie_recipe_id, []).append(row.date)
        # Only with a window: at 0, swap_options treats any cook as blocking (F82).
        if no_repeat_days > 0:
            for meal in stored_counted(plan):
                plan_cooks.setdefault(meal.recipe_id, []).append(meal.date)
        labels = (
            self._classification.labels()
            if self._classification is not None
            else ClassificationResult()
        )
        cached = with_ai_levels(self._library.cached(), labels)
        return swap_options(
            cached,
            slot.date,
            no_repeat_days,
            history,
            plan_cooks,
            slot.mealie_recipe_id,
            meal=Meal(slot.meal),
            meal_fit=meal_fits(cached, labels.meal_fit),
            rank=self._rank(plan, slot, cached, labels),
        )

    def _rank(
        self,
        plan: Plan,
        slot: PlanSlot,
        cached: tuple[Recipe, ...],
        labels: ClassificationResult,
    ) -> dict[str, tuple[int, int]] | None:
        """Per recipe, its preference points and the plan's reuse with it in ``slot`` (F76).

        None for a plan without preferences, which keeps the options in name order.
        """
        preferences = [Preference(value) for value in plan.preferences]
        if not preferences:
            return None
        ignore = staple_set(self._settings.get().staples)
        names = {
            recipe.id: resolve(sorted(recipe.ingredient_keys), labels.ingredients, ignore)
            for recipe in cached
        }
        others = [
            names[row.mealie_recipe_id]
            for row in self._plans.slots(plan.id)
            if row.id != slot.id
            and row.kind == SlotKind.RECIPE.value
            and row.mealie_recipe_id in names
        ]
        others.extend(names[m.recipe_id] for m in stored_counted(plan) if m.recipe_id in names)
        reuse = reuse_with_each(others, names, name_weights(names.values()))
        return {
            recipe.id: (preference_points(recipe.levels, preferences), reuse[recipe.id])
            for recipe in cached
        }

    def options(self, plan_id: int, slot_id: int) -> SlotOptions | None:
        """The recipes allowed in the slot, or None for an unknown plan or slot (F10)."""
        plan = self._plans.get(plan_id)
        slot = self._plans.slot(plan_id, slot_id)
        if plan is None or slot is None:
            return None
        return SlotOptions(slot.id, self._allowed(plan, slot))

    def swap(self, plan_id: int, slot_id: int, recipe_id: str) -> SwapResult:
        """Put an allowed library recipe into the slot (F10)."""
        plan = self._plans.get(plan_id)
        slot = self._plans.slot(plan_id, slot_id)
        if plan is None or slot is None:
            return SwapResult.NOT_FOUND
        chosen = next((r for r in self._allowed(plan, slot) if r.id == recipe_id), None)
        if chosen is None:
            return SwapResult.NOT_ALLOWED
        key = (slot.date, slot.meal)
        states = apply_swap(self._states(plan_id), key, chosen)
        self._store(plan, states, key)
        return SwapResult.DONE

    def clear(self, plan_id: int, slot_id: int) -> bool:
        """Empty the slot; False for an unknown plan or slot (F10)."""
        plan = self._plans.get(plan_id)
        slot = self._plans.slot(plan_id, slot_id)
        if plan is None or slot is None:
            return False
        states = apply_clear(self._states(plan_id), (slot.date, slot.meal))
        self._store(plan, states, None)
        return True

    def _store(
        self, plan: Plan, states: tuple[SlotState, ...], edited: tuple[dt.date, str] | None
    ) -> None:
        servings = {recipe.id: recipe.servings for recipe in self._library.cached()}
        recomputed = recompute_leftovers(
            states,
            edited=edited,
            people=plan.people,
            mode=LeftoverMode(plan.leftovers),
            servings=servings,
        )
        self._plans.apply_states(plan.id, recomputed)
        self._session.commit()
