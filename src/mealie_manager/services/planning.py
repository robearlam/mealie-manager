"""Plan creation and viewing (F03)."""

import datetime as dt
import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.db.repositories import (
    PlanRepository,
    SettingsRepository,
    SuggestionRepository,
    stored_counted,
)
from mealie_manager.domain.counted import counted_meals
from mealie_manager.domain.domains import list_site
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.ingredients import IngredientLabel, resolve, staple_set
from mealie_manager.domain.insights import (
    LevelChip,
    PlanInsights,
    PreferenceFigure,
    format_saving,
    level_chips,
    plan_insights,
    preference_figures,
    suggestion_saving,
)
from mealie_manager.domain.levels import (
    Preference,
    RecipeLevels,
    preference_points,
    recorded_levels,
)
from mealie_manager.domain.mealfit import meal_fits
from mealie_manager.domain.models import (
    MEAL_ORDER,
    CountedMeal,
    LeftoverMode,
    Meal,
    Placement,
    PlanRequest,
    Recipe,
    SlotKind,
)
from mealie_manager.domain.planner import MAX_NODES, PlanOutcome, plan_meals, serving_note
from mealie_manager.domain.slots import Slot, build_slots
from mealie_manager.domain.suggestions import shared_ingredients, union_keys
from mealie_manager.domain.variety import history_window, last_cooks
from mealie_manager.messages import SUGGESTION_READBACK_FAILED
from mealie_manager.services.classification import (
    ClassificationResult,
    ClassificationService,
    failure_message,
    with_ai_levels,
)
from mealie_manager.services.library import LibraryService
from mealie_manager.services.progress import NO_PROGRESS, ProgressReporter, RunStep


def history_for(
    client: MealieClient | None, start: dt.date, no_repeat_days: int
) -> dict[str, dt.date]:
    """Last cook date per recipe from Mealie's meal plan; no request when not needed (F12)."""
    window = history_window(start, no_repeat_days)
    if window is None or client is None:
        return {}
    return last_cooks(client.mealplans(*window), window)


def counted_for(
    client: MealieClient | None,
    recipes: Sequence[Recipe],
    slots: Sequence[Slot],
    reuse_existing: bool,
) -> tuple[CountedMeal, ...]:
    """The meals already in Mealie on the plan's dates; no request when unticked (F82)."""
    if not reuse_existing or client is None:
        return ()
    dates = [slot.date for slot in slots]
    return counted_meals(client.mealplans(min(dates), max(dates)), recipes, slots)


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
    id: int = 0
    servings: int | None = None
    shared: tuple[tuple[str, int], ...] = ()
    leftover_from: tuple[dt.date, str] | None = None
    chips: tuple[LevelChip, ...] = ()


@dataclass(frozen=True, slots=True)
class SuggestionView:
    """A web suggestion as the plan page shows it (F06)."""

    id: int
    url: str
    title: str
    site: str
    ingredients: tuple[str, ...]
    status: str
    placement: str
    target_key: tuple[dt.date, str] | None
    servings: int | None = None
    saving_text: str = ""
    shared_keys: frozenset[str] = frozenset()
    placement_label: str = ""
    replaced_name: str = ""
    readback_text: str = ""
    list_site: str | None = None  # what the card's block and allow checkboxes name (ADR-022)
    chips: tuple[LevelChip, ...] = ()

    @property
    def target(self) -> str:
        """``<YYYY-MM-DD>-<meal>`` of the target slot, or ``none``."""
        if self.target_key is None:
            return "none"
        return f"{self.target_key[0].isoformat()}-{self.target_key[1]}"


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
    exhaustive: bool = True
    suggestions: tuple[SuggestionView, ...] = ()
    insights: PlanInsights = field(default_factory=PlanInsights)
    classification_failed: bool = False
    ingredients_failed: bool = False
    preferences: tuple[Preference, ...] = ()
    figures: tuple[PreferenceFigure, ...] = ()
    counted: tuple[str, ...] = ()  # names of the meals already in Mealie, in stored order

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


@dataclass(frozen=True, slots=True)
class PlanSummary:
    """One line of the plan list."""

    id: int
    start: dt.date
    end: dt.date


class PlanService:
    """Create a draft plan with one slot per (day, meal), filled by the planner."""

    def __init__(
        self,
        session: Session,
        library: LibraryService,
        clock: Clock,
        client: MealieClient | None,
        *,
        classification: ClassificationService | None = None,
    ) -> None:
        self._session = session
        self._library = library
        self._clock = clock
        self._client = client
        self._classification = classification
        self._plans = PlanRepository(session)
        self._settings = SettingsRepository(session)
        self._suggestions = SuggestionRepository(session)

    def _refresh_library(self) -> tuple[Recipe, ...]:
        """Refresh the cache; until one clean full read is done, read every recipe's detail (N2)."""
        settings = self._settings.get()
        done = settings.tags_reread_done and settings.nutrition_reread_done
        recipes = self._library.refresh(full_detail=not done)
        if not done and not self._library.detail_failed:
            self._settings.mark_rereads_done()
            self._session.commit()
        return recipes

    def _classify(self, reporter: ProgressReporter = NO_PROGRESS) -> ClassificationResult:
        """Label new and changed recipes first; empty without a service or a provider (N2)."""
        if self._classification is None:
            reporter.skip(RunStep.SORT)
            return ClassificationResult()
        return self._classification.classify(reporter)

    def _warn_classification(
        self, labels: ClassificationResult, reporter: ProgressReporter
    ) -> None:
        """Regenerate has no sorting step of its own to show; the building step carries it."""
        if self._classification is None:
            return
        message = failure_message(labels, self._classification.provider_name())
        if message is not None:
            reporter.warn(RunStep.BUILD, message)

    def _generate(
        self,
        recipes: Sequence[Recipe],
        slots: Sequence[Slot],
        *,
        start: dt.date,
        people: int,
        leftovers: LeftoverMode,
        seed: int,
        classification: ClassificationResult,
        avoid: frozenset[str] = frozenset(),
        preferences: Sequence[Preference] = (),
        counted: Sequence[CountedMeal] = (),
    ) -> PlanOutcome:
        """Run the planner with the stored settings and Mealie's history (F04, F12).

        ``classification`` gives the AI meal fit (C4), its levels fill Mealie's gaps (F79), and
        its ingredient labels are for reuse (T036).
        ``avoid`` holds recipe ids to use only where nothing else fills a slot (F25).
        ``preferences`` rank recipes by their levels, ahead of reuse (F76).
        ``counted`` meals are reused from and count for no-repeat, but fill no slot (F82).
        """
        settings = self._settings.get()
        no_repeat_days = settings.no_repeat_days
        recipes = with_ai_levels(recipes, classification)
        return plan_meals(
            recipes,
            slots,
            settings.staples,
            seed,
            # Read at call time: tests lower services.planning.MAX_NODES to force a cut-off.
            max_nodes=MAX_NODES,
            no_repeat_days=no_repeat_days,
            last_cooked=history_for(self._client, start, no_repeat_days),
            people=people,
            leftovers=leftovers,
            meal_fit=meal_fits(recipes, classification.meal_fit),
            labels=classification.ingredients,
            avoid_recipe_ids=avoid,
            points={r.id: preference_points(r.levels, preferences) for r in recipes}
            if preferences
            else None,
            counted=[(meal.recipe_id, meal.date) for meal in counted],
        )

    def regenerate(
        self, plan_id: int, seed: int | None = None, reporter: ProgressReporter = NO_PROGRESS
    ) -> bool:
        """Replace all slots with a fresh planner result under a new seed (F10).

        Returns False for an unknown plan. Mealie errors propagate and change nothing.
        """
        plan = self._plans.get(plan_id)
        if plan is None:
            return False
        reporter.start(RunStep.BUILD)
        recipes = self._refresh_library()
        labels = self._classify()
        old_seed = plan.seed
        new_seed = seed if seed is not None else secrets.randbits(32)
        while seed is None and new_seed == old_seed:
            new_seed = secrets.randbits(32)
        slots = build_slots(plan.start_date, plan.days, [Meal(meal) for meal in plan.meals])
        avoid = frozenset(
            row.mealie_recipe_id
            for row in self._plans.slots(plan_id)
            if row.kind == SlotKind.RECIPE.value and row.mealie_recipe_id
        )
        counted = counted_for(self._client, recipes, slots, plan.reuse_existing)
        outcome = self._generate(
            recipes,
            slots,
            start=plan.start_date,
            people=plan.people,
            leftovers=LeftoverMode(plan.leftovers),
            seed=new_seed,
            classification=labels,
            avoid=avoid,
            preferences=[Preference(value) for value in plan.preferences],
            counted=counted,
        )
        self._plans.set_seed(plan_id, new_seed)
        self._plans.set_counted_meals(plan_id, counted)
        self._plans.set_exhaustive(plan_id, outcome.exhaustive)
        self._plans.set_classification_failed(
            plan_id, labels.recipes_failed or labels.dishes_failed, labels.ingredients_failed
        )
        # Slot rows are recreated, so old suggestions would point at nothing (F06).
        self._suggestions.delete_for_plan(plan_id)
        self._plans.replace_slots(plan_id, outcome.slots)
        self._session.commit()
        # Warned after the Mealie calls, so one that fails still marks this running step.
        self._warn_classification(labels, reporter)
        reporter.done(RunStep.BUILD)
        return True

    def set_discovery_status(self, plan_id: int, message: str | None) -> None:
        """Keep web discovery's message for the plan page to show once (ADR-015)."""
        self._plans.set_discovery_status(plan_id, message)
        self._session.commit()

    def take_discovery_status(self, plan_id: int) -> str | None:
        """The stored discovery message, cleared as it is read."""
        plan = self._plans.get(plan_id)
        if plan is None or not plan.discovery_status:
            return None
        message = plan.discovery_status
        self.set_discovery_status(plan_id, None)
        return message

    def create(self, request: PlanRequest, reporter: ProgressReporter = NO_PROGRESS) -> int:
        """Refresh the recipe cache, then store the plan and return its id (F03, F12)."""
        reporter.start(RunStep.READ)
        recipes = self._refresh_library()
        reporter.done(RunStep.READ)
        labels = self._classify(reporter)
        reporter.start(RunStep.BUILD)
        seed = request.seed if request.seed is not None else secrets.randbits(32)
        chosen = set(request.meals)
        meals = [meal for meal in MEAL_ORDER if meal in chosen]
        slots = build_slots(request.start, request.days, meals)
        preferences = self._usable(request.preferences)
        counted = counted_for(self._client, recipes, slots, request.reuse_existing)
        outcome = self._generate(
            recipes,
            slots,
            start=request.start,
            people=request.people,
            leftovers=request.leftovers,
            seed=seed,
            classification=labels,
            preferences=preferences,
            counted=counted,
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
            exhaustive=outcome.exhaustive,
            classification_failed=labels.recipes_failed or labels.dishes_failed,
            ingredients_failed=labels.ingredients_failed,
            preferences=[preference.value for preference in preferences],
            reuse_existing=request.reuse_existing,
            counted=counted,
        )
        self._session.commit()
        reporter.done(RunStep.BUILD)
        return plan_id

    def _usable(self, chosen: Sequence[Preference]) -> tuple[Preference, ...]:
        """The chosen preferences in fixed order; cost needs a provider with a model (F75)."""
        has_ai = (
            self._classification is not None and self._classification.provider_name() is not None
        )
        return tuple(
            preference
            for preference in Preference
            if preference in chosen and (has_ai or preference is not Preference.LOWER_COST)
        )

    @staticmethod
    def _note(
        kind: str, recipe_id: str | None, servings: dict[str, int | None], people: int
    ) -> str | None:
        if kind != SlotKind.RECIPE.value or recipe_id is None or recipe_id not in servings:
            return None
        return serving_note(servings[recipe_id], people)

    @staticmethod
    def _shared(
        kind: str,
        recipe_id: str | None,
        recipe_keys: dict[str, frozenset[str]],
        counts: dict[str, int],
    ) -> tuple[tuple[str, int], ...]:
        """The slot's recipe keys that two or more cooked meals use, sorted (F15)."""
        if kind != SlotKind.RECIPE.value or recipe_id is None:
            return ()
        keys = recipe_keys.get(recipe_id, ())
        return tuple(sorted((key, counts[key]) for key in keys if key in counts))

    def summaries(self, hidden: Callable[[], int | None]) -> tuple[PlanSummary, ...]:
        """The stored plans, newest first, without the one ``hidden`` names (N1)."""
        plans = self._plans.newest_first()
        # Asked after the read: the other order could list a plan stored by a run still active.
        skip = hidden()
        return tuple(
            PlanSummary(
                plan.id, plan.start_date, plan.start_date + dt.timedelta(days=plan.days - 1)
            )
            for plan in plans
            if plan.id != skip
        )

    def get(self, plan_id: int) -> PlanView | None:
        """The plan and its slots, or None when it does not exist."""
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        cached = self._library.cached()
        servings = {recipe.id: recipe.servings for recipe in cached}
        staples = self._settings.get().staples
        ignore = staple_set(staples)
        classified = (
            self._classification.labels() if self._classification else ClassificationResult()
        )
        labels = classified.ingredients
        # Resolved names (canonical when classified, staples dropped), the planner's own view (C5).
        recipe_keys = {
            recipe.id: frozenset(resolve(recipe.ingredient_keys, labels, ignore))
            for recipe in cached
        }
        rows = self._plans.slots(plan_id)
        states = [
            SlotState(row.date, row.meal, SlotKind(row.kind), row.mealie_recipe_id, row.recipe_name)
            for row in rows
        ]
        counted = stored_counted(plan)
        counted_ids = tuple(meal.recipe_id for meal in counted)
        insights = plan_insights(states, recipe_keys, staples, counted_ids)
        counts = dict(insights.shared_counts)
        targets = {row.id: (row.date, row.meal) for row in rows}
        levels = {recipe.id: recipe.levels for recipe in with_ai_levels(cached, classified)}
        preferences = tuple(Preference(value) for value in plan.preferences)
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
                row.id,
                servings.get(row.mealie_recipe_id) if row.mealie_recipe_id else None,
                self._shared(row.kind, row.mealie_recipe_id, recipe_keys, counts),
                targets.get(row.leftover_of_slot_id)
                if row.kind == SlotKind.LEFTOVER.value and row.leftover_of_slot_id is not None
                else None,
                chips=level_chips(levels.get(row.mealie_recipe_id, RecipeLevels()), preferences)
                if row.kind == SlotKind.RECIPE.value and row.mealie_recipe_id
                else (),
            )
            for row in rows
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
            exhaustive=plan.exhaustive,
            classification_failed=plan.classification_failed,
            ingredients_failed=plan.ingredients_failed,
            preferences=preferences,
            figures=preference_figures(states, levels, preferences),
            counted=tuple(meal.name for meal in counted),
            insights=insights,
            suggestions=self._suggestion_views(
                plan_id, states, recipe_keys, staples, targets, labels, preferences, counted_ids
            ),
        )

    def _suggestion_views(
        self,
        plan_id: int,
        states: Sequence[SlotState],
        recipe_keys: dict[str, frozenset[str]],
        staples: Sequence[str],
        targets: dict[int, tuple[dt.date, str]],
        labels: Mapping[str, IngredientLabel],
        preferences: Sequence[Preference],
        counted_ids: Sequence[str],
    ) -> tuple[SuggestionView, ...]:
        """Suggestion cards with the saving against the current plan (F06, C5).

        ``recipe_keys`` and the suggestion's ingredients are compared as resolved names.
        """
        ignore = staple_set(staples)
        cooked = [state for state in states if state.kind is SlotKind.RECIPE]
        # Cards highlight what a counted meal uses too (F82); the saving never does.
        used_keys = union_keys(cooked, recipe_keys, ignore).union(
            *(recipe_keys.get(recipe_id, frozenset()) for recipe_id in counted_ids)
        )
        names = {state.key: state.recipe_name for state in states}
        views: list[SuggestionView] = []
        for row in self._suggestions.for_plan(plan_id):
            target = targets.get(row.target_slot_id) if row.target_slot_id is not None else None
            placement = Placement(row.placement)
            names_in = frozenset(resolve(row.ingredients, labels, ignore))
            delta = suggestion_saving(states, recipe_keys, staples, names_in, placement, target)
            label = f"{target[0].strftime('%a %d %b')} · {target[1]}" if target else ""
            replaced = (names.get(target) or "") if target and placement is Placement.SWAP else ""
            views.append(
                SuggestionView(
                    row.id,
                    row.url,
                    row.title,
                    row.domain,
                    tuple(row.ingredients),
                    row.status,
                    row.placement,
                    target,
                    row.servings,
                    format_saving(delta),
                    shared_ingredients(row.ingredients, labels, ignore, used_keys),
                    label,
                    replaced,
                    _readback_text(row.status, row.title, row.readback_error),
                    list_site=list_site(row.url),
                    chips=level_chips(recorded_levels(row.levels), preferences),
                )
            )
        return tuple(views)


def _readback_text(status: str, title: str, error: str | None) -> str:
    """The card message for an import Mealie made but could not return yet (F47)."""
    if status != "pending" or error is None:
        return ""
    return SUGGESTION_READBACK_FAILED.format(title=title, error=error)
