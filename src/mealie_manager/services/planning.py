"""Plan creation and viewing (F03)."""

import datetime as dt
import secrets
from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.repositories import PlanRepository, SettingsRepository
from mealie_manager.domain.ingredients import staple_set
from mealie_manager.domain.models import MEAL_ORDER, PlanRequest, SlotKind
from mealie_manager.domain.planner import plan_meals, serving_note
from mealie_manager.domain.slots import build_slots
from mealie_manager.domain.variety import history_window, last_cooks
from mealie_manager.services.library import LibraryService


@dataclass(frozen=True, slots=True)
class SlotView:
    date: dt.date
    meal: str
    kind: str
    recipe_id: str | None
    recipe_name: str | None
    note: str | None = None
    save_status: str = "pending"
    save_error: str | None = None


@dataclass(frozen=True, slots=True)
class PlanView:
    id: int
    start: dt.date
    days: int
    people: int
    meals: tuple[str, ...]
    leftovers: str
    status: str
    slots: tuple[SlotView, ...]

    @property
    def end(self) -> dt.date:
        return self.start + dt.timedelta(days=self.days - 1)

    @property
    def dates(self) -> tuple[dt.date, ...]:
        return tuple(self.start + dt.timedelta(days=offset) for offset in range(self.days))

    def slot(self, day: dt.date, meal: str) -> SlotView | None:
        for item in self.slots:
            if item.date == day and item.meal == meal:
                return item
        return None


class PlanService:
    """Create a draft plan with one slot per (day, meal), filled by the planner."""

    def __init__(
        self,
        session: Session,
        library: LibraryService,
        clock: Clock,
        client: MealieClient | None = None,
    ) -> None:
        self._session = session
        self._library = library
        self._clock = clock
        self._client = client
        self._plans = PlanRepository(session)
        self._settings = SettingsRepository(session)

    def _history(self, start: dt.date, no_repeat_days: int) -> dict[str, dt.date]:
        """Last cook date per recipe from Mealie's meal plan; no request when not needed (F12)."""
        window = history_window(start, no_repeat_days)
        if window is None or self._client is None:
            return {}
        return last_cooks(self._client.mealplans(*window), window)

    def create(self, request: PlanRequest) -> int:
        """Refresh the recipe cache, then store the plan and return its id (F03, F12)."""
        recipes = self._library.refresh()
        seed = request.seed if request.seed is not None else secrets.randbits(32)
        chosen = set(request.meals)
        meals = [meal for meal in MEAL_ORDER if meal in chosen]
        slots = build_slots(request.start, request.days, meals)
        settings = self._settings.get()
        staples = staple_set(settings.staples)
        no_repeat_days = settings.no_repeat_days
        last_cooked = self._history(request.start, no_repeat_days)
        outcome = plan_meals(
            recipes,
            slots,
            staples,
            seed,
            no_repeat_days=no_repeat_days,
            last_cooked=last_cooked,
            people=request.people,
            leftovers=request.leftovers,
        )
        plan_id = self._plans.add(
            created_at=self._clock.now(),
            start=request.start,
            days=request.days,
            people=request.people,
            meals=[meal.value for meal in meals],
            leftovers=request.leftovers.value,
            seed=seed,
            slots=outcome.slots,
        )
        self._session.commit()
        return plan_id

    @staticmethod
    def _note(
        kind: str, recipe_id: str | None, servings: dict[str, int | None], people: int
    ) -> str | None:
        if kind != SlotKind.RECIPE.value or recipe_id is None or recipe_id not in servings:
            return None
        return serving_note(servings[recipe_id], people)

    def get(self, plan_id: int) -> PlanView | None:
        """The plan and its slots, or None when it does not exist."""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        servings = {recipe.id: recipe.servings for recipe in self._library.cached()}
        slots = tuple(
            SlotView(
                row.date,
                row.meal,
                row.kind,
                row.mealie_recipe_id,
                row.recipe_name,
                self._note(row.kind, row.mealie_recipe_id, servings, plan.people),
                row.save_status,
                row.save_error,
            )
            for row in self._plans.slots(plan_id)
        )
        return PlanView(
            id=plan.id,
            start=plan.start_date,
            days=plan.days,
            people=plan.people,
            meals=tuple(plan.meals),
            leftovers=plan.leftovers,
            status=plan.status,
            slots=slots,
        )
