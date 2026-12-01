"""Web recipe discovery for a generated plan (F06).

The linked provider's finder returns URLs; each one goes through a fixed pipeline of drops and
Mealie's ``test_scrape``. Survivors are stored as ``pending`` suggestions. Nothing is written to
Mealie here, and nothing from the LLM reply is kept except URLs.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmError, RecipeUrlFinder
from mealie_manager.clients.mealie import MealieApiError, MealieClient, MealieError
from mealie_manager.clock import Clock
from mealie_manager.db.models import PlanSlot, Suggestion
from mealie_manager.db.repositories import (
    DeniedUrlRepository,
    PlanRepository,
    SettingsRepository,
    SuggestionRepository,
)
from mealie_manager.domain.domains import normalise_url, url_host
from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import IngredientLabel, ingredient_keys, resolve, staple_set
from mealie_manager.domain.models import Meal, Placement, ScrapePreview, SiteRuleKind, SlotKind
from mealie_manager.domain.suggestions import SuggestionFit, place, placement_fits
from mealie_manager.messages import (
    SUGGESTION_ALREADY_APPROVED,
    SUGGESTION_ALREADY_DENIED,
    SUGGESTION_DENIED,
    SUGGESTION_DENY_AFTER_IMPORT,
    SUGGESTION_IMPORT_FAILED,
    SUGGESTION_IMPORTED_NOT_PLACED,
    SUGGESTION_IMPORTED_PLACED,
    SUGGESTION_IMPORTED_REPEAT,
    SUGGESTION_IMPORTED_SLOT_CHANGED,
    SUGGESTION_IMPORTED_UNPLACED,
)
from mealie_manager.services.classification import ClassificationService
from mealie_manager.services.library import LibraryService
from mealie_manager.services.plan_editing import PlanEditService, SwapResult
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.site_rules import SiteRulesService

logger = logging.getLogger(__name__)


class ReviewOutcome(StrEnum):
    """What approving or denying a suggestion did."""

    IMPORTED = "imported"
    DENIED = "denied"
    FAILED = "failed"
    UNCHANGED = "unchanged"


@dataclass(frozen=True, slots=True)
class ReviewResult:
    """The plan a suggestion belongs to, what happened, and the text to show (F07)."""

    plan_id: int
    outcome: ReviewOutcome
    message: str


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """``asked`` is the count given to the finder (0 = not called); ``status`` is a failure text."""

    asked: int
    stored: int
    status: str | None


@dataclass(frozen=True, slots=True)
class _Applied:
    """Whether an imported recipe went into its slot, and the message to show."""

    placed: bool
    message: str


@dataclass(slots=True)
class _Run:
    """Working state of one discovery: the plan as it would look with accepted suggestions."""

    plan_id: int
    states: dict[SlotKey, SlotState]
    slot_ids: dict[SlotKey, int]
    resolved: dict[str, Mapping[str, int]]
    plan_keys: frozenset[str]
    labels: Mapping[str, IngredientLabel]
    staple_keys: frozenset[str]
    no_repeat_days: int
    library_urls: frozenset[str]
    seen: set[str]
    claimed: set[SlotKey] = field(default_factory=set)
    stored: int = 0
    notes: list[str] = field(default_factory=list)

    def extend(self, names: Mapping[str, int], title: str, key: SlotKey | None) -> None:
        """Count an accepted suggestion as cooked in its target slot, if it has one."""
        if key is None:
            return
        self.claimed.add(key)
        fake_id = f"web:{self.stored}"
        self.resolved[fake_id] = names
        old = self.states[key]
        self.states[key] = SlotState(old.date, old.meal, SlotKind.RECIPE, fake_id, title)


class SuggestionService:
    """Find web recipes for a plan and queue them for review (F06)."""

    def __init__(
        self,
        session: Session,
        client: MealieClient,
        providers: ProviderService,
        library: LibraryService,
        sites: SiteRulesService,
        clock: Clock,
        *,
        classification: ClassificationService | None = None,
    ) -> None:
        self._classification = classification
        self._session = session
        self._client = client
        self._providers = providers
        self._library = library
        self._sites = sites
        self._clock = clock
        self._plans = PlanRepository(session)
        self._settings = SettingsRepository(session)
        self._suggestions = SuggestionRepository(session)
        self._denied = DeniedUrlRepository(session)

    def discover(self, plan_id: int) -> DiscoveryResult:
        """Ask the linked provider for recipe URLs and queue the ones that survive (F06)."""
        if self._providers.linked_name() is None:
            return DiscoveryResult(0, 0, None)
        run = self._start(plan_id)
        if run is None:
            return DiscoveryResult(0, 0, None)
        empties = sum(1 for state in run.states.values() if state.kind is SlotKind.EMPTY)
        asked = self._settings.get().suggestion_count + empties
        if asked == 0:
            return DiscoveryResult(0, 0, None)
        try:
            finder = self._providers.finder()
            if finder is None:
                return DiscoveryResult(0, 0, None)
            urls = self._ask(finder, run, asked)
        except LlmError as exc:
            return DiscoveryResult(asked, 0, exc.user_message)
        status = self._process(run, urls) or ". ".join(run.notes) or None
        self._session.commit()
        return DiscoveryResult(asked, run.stored, status)

    def approve(self, suggestion_id: int) -> ReviewResult | None:
        """Import a pending suggestion into Mealie and place it if it still fits (F07).

        None means the id is unknown. A Mealie failure leaves the suggestion pending.
        """
        row = self._suggestions.get(suggestion_id)
        if row is None:
            return None
        if row.status in ("approved", "auto_imported"):
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_APPROVED)
        if row.status == "denied":
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_DENIED)
        return self._import_and_apply(row, "approved")[0]

    def _import_and_apply(self, row: Suggestion, status: str) -> tuple[ReviewResult, bool]:
        """Import the row's URL, record ``status`` and place it; whether it was placed (F07, F08).

        The one path shared by approval and allow-listed auto-import. A Mealie failure writes
        nothing to the row.
        """
        try:
            detail = self._client.get_recipe(self._client.create_from_url(row.url))
        except MealieError as exc:
            text = SUGGESTION_IMPORT_FAILED.format(title=row.title, error=exc.user_message)
            return ReviewResult(row.plan_id, ReviewOutcome.FAILED, text), False
        self._library.add(detail)
        self._suggestions.set_status(row.id, status, mealie_recipe_id=detail.id)
        self._session.commit()
        applied = self._apply(row, detail.id)
        return ReviewResult(row.plan_id, ReviewOutcome.IMPORTED, applied.message), applied.placed

    def _apply(self, row: Suggestion, recipe_id: str) -> _Applied:
        """Put the imported recipe in its target slot when still valid; the message to show."""
        title = row.title
        slot = (
            self._plans.slot(row.plan_id, row.target_slot_id)
            if row.target_slot_id is not None
            else None
        )
        if slot is None:
            return _Applied(False, SUGGESTION_IMPORTED_UNPLACED.format(title=title))
        label = f"{slot.date.isoformat()} {slot.meal}"
        if not placement_fits(Placement(row.placement), SlotKind(slot.kind)):
            return _Applied(False, SUGGESTION_IMPORTED_SLOT_CHANGED.format(title=title, slot=label))
        editor = PlanEditService(self._session, self._library, self._client)
        try:
            result = editor.swap(row.plan_id, slot.id, recipe_id)
        except MealieError as exc:
            text = SUGGESTION_IMPORTED_NOT_PLACED.format(title=title, error=exc.user_message)
            return _Applied(False, text)
        if result is SwapResult.DONE:
            return _Applied(True, SUGGESTION_IMPORTED_PLACED.format(title=title, slot=label))
        if result is SwapResult.NOT_ALLOWED:
            return _Applied(False, SUGGESTION_IMPORTED_REPEAT.format(title=title, slot=label))
        return _Applied(False, SUGGESTION_IMPORTED_SLOT_CHANGED.format(title=title, slot=label))

    def deny(self, suggestion_id: int) -> ReviewResult | None:
        """Remember a pending suggestion's URL as denied for good; no slot changes (F07)."""
        row = self._suggestions.get(suggestion_id)
        if row is None:
            return None
        if row.status in ("approved", "auto_imported"):
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_DENY_AFTER_IMPORT)
        if row.status == "denied":
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_DENIED)
        self._denied.add(normalise_url(row.url) or row.url, self._clock.now())
        self._suggestions.set_status(row.id, "denied")
        self._session.commit()
        text = SUGGESTION_DENIED.format(title=row.title)
        return ReviewResult(row.plan_id, ReviewOutcome.DENIED, text)

    def _ask(self, finder: RecipeUrlFinder, run: _Run, asked: int) -> list[str]:
        exclude = sorted(e.domain for e in self._sites.list() if e.rule is SiteRuleKind.DENY)
        return finder.find_recipe_urls(sorted(run.plan_keys), asked, exclude)

    def _start(self, plan_id: int) -> _Run | None:
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        rows = self._plans.slots(plan_id)
        settings = self._settings.get()
        library = self._library.cached()
        staple_keys = staple_set(settings.staples)
        labels = {} if self._classification is None else self._classification.labels().ingredients
        resolved: dict[str, Mapping[str, int]] = {
            recipe.id: resolve(recipe.ingredient_keys, labels, staple_keys) for recipe in library
        }
        states = {(row.date, row.meal): _state(row) for row in rows}
        cooked = {s.recipe_id for s in states.values() if s.kind is SlotKind.RECIPE}
        plan_keys = frozenset().union(*(resolved.get(i or "", {}).keys() for i in cooked))
        known = {normalise_url(r.org_url) for r in library if r.org_url}
        existing = self._suggestions.for_plan(plan_id)
        stored = {normalise_url(row.url) for row in existing}
        by_id = {row.id: (row.date, row.meal) for row in rows}
        pending = {
            by_id[row.target_slot_id]
            for row in existing
            if row.status == "pending"
            and row.target_slot_id is not None
            and row.target_slot_id in by_id
        }
        return _Run(
            plan_id=plan_id,
            states=states,
            slot_ids={(row.date, row.meal): row.id for row in rows},
            resolved=resolved,
            plan_keys=plan_keys,
            labels=labels,
            staple_keys=staple_keys,
            no_repeat_days=settings.no_repeat_days,
            library_urls=frozenset(url for url in known if url),
            seen={url for url in stored if url},
            claimed=pending,
        )

    def _process(self, run: _Run, urls: list[str]) -> str | None:
        """Run every URL through the pipeline; a Mealie auth or outage error stops the run."""
        for raw in urls:
            try:
                self._consider(run, raw)
            except MealieError as exc:
                return exc.user_message
        return None

    def _consider(self, run: _Run, raw: str) -> None:
        url = self._acceptable(run, raw)
        if url is None:
            return
        run.seen.add(url)  # a repeat in the same reply is never fetched twice
        preview = self._scrape(url)
        if preview is None:
            return
        keys = ingredient_keys(preview.ingredients)
        if not preview.name.strip() or not keys:
            return
        title = preview.name.strip()
        fit = self._fit(run, title, keys)
        if fit is None:
            return
        choice = place(
            fit,
            list(run.states.values()),
            run.resolved,
            (),
            run.no_repeat_days,
            locked=run.claimed,
        )
        names = fit.names
        target = run.slot_ids[choice.slot] if choice.slot is not None else None
        host = url_host(url) or ""
        suggestion_id = self._suggestions.add(
            plan_id=run.plan_id,
            url=url,
            domain=host,
            title=title,
            servings=preview.servings,
            ingredients=sorted(keys),
            placement=choice.kind.value,
            target_slot_id=target,
        )
        placed = True
        if self._sites.rule_for(host) is SiteRuleKind.ALLOW:
            row = self._suggestions.get(suggestion_id)
            if row is None:
                return
            result, placed = self._import_and_apply(row, "auto_imported")
            if result.outcome is ReviewOutcome.FAILED:
                self._suggestions.delete(suggestion_id)
                logger.warning("Auto-import dropped %s: %s", url, result.message)
                return
            if not placed:
                run.notes.append(result.message)
        run.stored += 1
        if placed:
            run.extend(names, title, choice.slot)

    def _fit(self, run: _Run, title: str, keys: frozenset[str]) -> SuggestionFit | None:
        """The suggestion's names and meals, or None when it is dropped (N2, C8).

        It is dropped when it is not a meal, fits none of the plan's meals, or has no
        non-staple ingredient. Without a provider, or when classification fails, it fits every
        meal.
        """
        meals: frozenset[Meal] | None = None
        labels = run.labels
        if self._classification is not None:
            result = self._classification.classify_suggestion(title, sorted(keys))
            meals = result.meals
            labels = {**run.labels, **result.ingredients}
        names = resolve(keys, labels, run.staple_keys)
        if not names:
            return None
        if meals is None:
            return SuggestionFit(names, frozenset(Meal))
        planned = {Meal(state.meal) for state in run.states.values()}
        if not meals & planned:
            return None
        return SuggestionFit(names, meals)

    def _acceptable(self, run: _Run, raw: str) -> str | None:
        """The normalised URL when no drop rule applies before fetching, else None."""
        url = normalise_url(raw)
        host = url_host(url) if url is not None else None
        if url is None or host is None:
            return None
        if self._sites.rule_for(host) is SiteRuleKind.DENY:
            return None
        if self._denied.is_denied(url) or url in run.seen or url in run.library_urls:
            return None
        return url

    def _scrape(self, url: str) -> ScrapePreview | None:
        """Mealie's preview, or None when the page is no recipe; other errors propagate."""
        try:
            return self._client.test_scrape(url)
        except MealieApiError:
            return None


def _state(row: PlanSlot) -> SlotState:
    return SlotState(row.date, row.meal, SlotKind(row.kind), row.mealie_recipe_id, row.recipe_name)
