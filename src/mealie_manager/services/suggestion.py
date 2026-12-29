"""Web recipe discovery for a generated plan (F06).

The linked provider's finder returns URLs; each one goes through a fixed pipeline of drops and
Mealie's ``test_scrape``. Survivors are stored as ``pending`` suggestions, each committed at once
so no write transaction is open across a network call (ADR-015). Only allow-listed sites are
imported into Mealie here, and nothing from the LLM reply is kept except URLs. Every import, on
approval or not, then has its ingredients parsed by Mealie (ADR-021).
"""

import logging
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import StrEnum

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmError, RecipeUrlFinder
from mealie_manager.clients.mealie import MealieApiError, MealieClient, MealieError
from mealie_manager.clock import Clock
from mealie_manager.db.models import PlanSlot, Suggestion
from mealie_manager.db.repositories import (
    ClassificationRepository,
    DeniedUrlRepository,
    PlanRepository,
    SettingsRepository,
    SuggestionRepository,
    stored_counted,
)
from mealie_manager.domain.domains import domain_matches, list_site, normalise_url, url_host
from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import IngredientLabel, ingredient_keys, resolve, staple_set
from mealie_manager.domain.levels import (
    Preference,
    RecipeLevels,
    ai_only,
    level_record,
    mealie_levels,
    merge_levels,
    poorly_matches,
    preference_points,
    recorded_levels,
)
from mealie_manager.domain.models import (
    Meal,
    Placement,
    Recipe,
    RecipeDetail,
    ScrapePreview,
    SiteRuleKind,
    SlotKind,
)
from mealie_manager.domain.suggestions import SuggestionFit, place, placement_fits
from mealie_manager.messages import (
    DISCOVERY_SHORTFALL,
    SUGGESTION_ALREADY_APPROVED,
    SUGGESTION_ALREADY_DENIED,
    SUGGESTION_DENIED,
    SUGGESTION_DENIED_BLOCKED,
    SUGGESTION_DENY_AFTER_IMPORT,
    SUGGESTION_IMPORT_FAILED,
    SUGGESTION_IMPORTED_NOT_PLACED,
    SUGGESTION_IMPORTED_PLACED,
    SUGGESTION_IMPORTED_REPEAT,
    SUGGESTION_IMPORTED_SLOT_CHANGED,
    SUGGESTION_IMPORTED_UNPLACED,
    SUGGESTION_NOT_PARSED,
    SUGGESTION_READBACK_FAILED,
)
from mealie_manager.services.classification import (
    ClassificationResult,
    ClassificationService,
    with_ai_levels,
)
from mealie_manager.services.ingredient_parsing import parse_imported
from mealie_manager.services.library import LibraryService
from mealie_manager.services.plan_editing import PlanEditService, SwapResult
from mealie_manager.services.progress import NO_PROGRESS, ProgressReporter, RunStep
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.site_rules import SiteRulesService

logger = logging.getLogger(__name__)

MAX_SEARCH_REQUESTS = 3  # searches per Make plan or Regenerate (ADR-016)


class ReviewOutcome(StrEnum):
    """What approving or denying a suggestion did."""

    IMPORTED = "imported"
    DENIED = "denied"
    FAILED = "failed"
    UNCHANGED = "unchanged"
    READBACK_FAILED = "readback_failed"  # imported, but not read back yet (ADR-018)


@dataclass(frozen=True, slots=True)
class ReviewResult:
    """The plan a suggestion belongs to, what happened, and the text to show (F07)."""

    plan_id: int
    outcome: ReviewOutcome
    message: str
    unparsed: bool = False  # imported, but its ingredients weren't parsed (F53)

    @property
    def status_text(self) -> str | None:
        """The page-level status; a read-back failure shows on its card instead (F47)."""
        return None if self.outcome is ReviewOutcome.READBACK_FAILED else self.message


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """``asked`` is the target, the first search's count (0 = not called); ``stored`` is the total
    over all searches; ``status`` is a failure, note or shortfall text."""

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
    preferences: tuple[Preference, ...] = ()  # the plan's ticked preferences and meals
    meals: tuple[Meal, ...] = ()
    points: Mapping[str, int] = field(default_factory=dict)  # recipe id -> preference points
    claimed: set[SlotKey] = field(default_factory=set)
    counted: tuple[Mapping[str, int], ...] = ()  # names of each meal already in Mealie (F82)
    dish_names: set[str] = field(default_factory=set)  # library names, and this run's imports
    stored: int = 0
    notes: list[str] = field(default_factory=list)
    replied: bool = False  # whether any search has answered
    # this run's pending suggestions: target slot -> (fake recipe id, title)
    virtual: dict[SlotKey, tuple[str, str]] = field(default_factory=dict)

    def extend(self, names: Mapping[str, int], title: str, key: SlotKey | None) -> None:
        """Count a pending suggestion as cooked in its target slot, if it has one."""
        if key is None:
            return
        self.claimed.add(key)
        fake_id = f"web:{self.stored}"
        self.resolved[fake_id] = names
        self.virtual[key] = (fake_id, title)
        self._put(key, fake_id, title)

    def reload(
        self,
        states: dict[SlotKey, SlotState],
        key: SlotKey,
        recipe_id: str,
        names: Mapping[str, int],
    ) -> None:
        """Take the stored slots after an auto-import into ``key``, keeping this run's pending
        suggestions in place except where leftovers now are (ADR-019)."""
        self.claimed.add(key)
        self.resolved[recipe_id] = names
        self.states = states
        for slot, (fake_id, title) in self.virtual.items():
            if states[slot].kind is not SlotKind.LEFTOVER:
                self._put(slot, fake_id, title)

    def _put(self, key: SlotKey, recipe_id: str, title: str) -> None:
        old = self.states[key]
        self.states[key] = SlotState(old.date, old.meal, SlotKind.RECIPE, recipe_id, title)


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

    def discover(
        self, plan_id: int, max_requests: int = 1, reporter: ProgressReporter = NO_PROGRESS
    ) -> DiscoveryResult:
        """Search until the target is met or ``max_requests`` is used up, queueing the URLs that
        survive (F06, F34). A shortfall is reported only when more than one search is allowed."""
        prepared = self._prepare(plan_id)
        if prepared is None:
            return self._not_searched(reporter)
        run, target = prepared
        reporter.start(RunStep.SEARCH)
        try:
            finder = self._providers.finder()
            if finder is None:
                return self._not_searched(reporter)
            error = self._search(finder, run, target, max_requests, reporter)
        except LlmError as exc:
            self._log_search_failure(exc)
            error = exc.user_message
            reporter.warn(RunStep.SEARCH, error)
            if run.replied:
                reporter.done(RunStep.CHECK)
            else:
                reporter.skip(RunStep.CHECK)
        else:
            if error is not None:
                reporter.warn(RunStep.CHECK, error)
            reporter.done(RunStep.CHECK)
        if error is not None:
            return DiscoveryResult(target, run.stored, error)
        notes = list(run.notes)
        if max_requests > 1 and run.stored < target:
            notes.append(DISCOVERY_SHORTFALL.format(found=run.stored, target=target))
        return DiscoveryResult(target, run.stored, ". ".join(notes) or None)

    def _prepare(self, plan_id: int) -> tuple[_Run, int] | None:
        """The run and its target, or None when there is nothing to search for."""
        if self._providers.active_name() is None:
            return None
        run = self._start(plan_id)
        if run is None:
            return None
        empties = sum(1 for state in run.states.values() if state.kind is SlotKind.EMPTY)
        target = self._settings.get().suggestion_count + empties  # before the run edits states
        return None if target == 0 else (run, target)

    @staticmethod
    def _not_searched(reporter: ProgressReporter) -> DiscoveryResult:
        reporter.skip(RunStep.SEARCH)
        reporter.skip(RunStep.CHECK)
        return DiscoveryResult(0, 0, None)

    def _search(
        self,
        finder: RecipeUrlFinder,
        run: _Run,
        target: int,
        max_requests: int,
        reporter: ProgressReporter,
    ) -> str | None:
        """Ask for what is still missing; the text of a Mealie error that stops the run."""
        for _ in range(max_requests):
            if run.stored >= target:
                break
            urls = self._ask(finder, run, target - run.stored)
            if not run.replied:
                run.replied = True
                reporter.done(RunStep.SEARCH)
                reporter.start(RunStep.CHECK)
                reporter.found(run.stored, target)
            error = self._process(run, urls, target, reporter)
            if error is not None:
                return error
        return None

    def _log_search_failure(self, exc: LlmError) -> None:
        """Provider, model, step and error class only: no key, message or traceback."""
        logger.warning(
            "Web search failed: provider=%s model=%s step=web_search error=%s",
            self._providers.active_name(),
            self._providers.active_model(),
            type(exc).__name__,
        )

    def approve(self, suggestion_id: int, allow_site: bool = False) -> ReviewResult | None:
        """Import a pending suggestion into Mealie and place it if it still fits (F07).

        None means the id is unknown. A Mealie failure leaves the suggestion pending.
        ``allow_site`` first puts the URL's site on Always allow, and that stays (F52).
        """
        row = self._suggestions.get(suggestion_id)
        if row is None:
            return None
        if row.status in ("approved", "auto_imported"):
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_APPROVED)
        if row.status == "denied":
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_DENIED)
        site = list_site(row.url) if allow_site else None
        if site is not None:
            self._sites.add(site, "allow")  # commits, so it stays if the import fails
        return self._import_and_apply(row, "approved")[0]

    def _import_and_apply(self, row: Suggestion, status: str) -> tuple[ReviewResult, str | None]:
        """Import the row's URL, record ``status`` and place it; the recipe id if placed (F07,
        F08, F47).

        The one path shared by approval and allow-listed auto-import. A row with a stored slug is
        only read back. A failed import writes nothing; a failed read-back keeps the slug.
        """
        slug = self._ensure_imported(row)
        if isinstance(slug, ReviewResult):
            return slug, None
        detail = self._read_back(row, slug)
        if isinstance(detail, ReviewResult):
            return detail, None
        parsed = parse_imported(self._client, detail)  # before any database write (ADR-015)
        self._library.add(parsed.detail)
        self._keep_levels(row, parsed.detail)
        self._suggestions.finish_import(row.id, status, detail.id)
        self._session.commit()
        applied = self._apply(row, detail.id)
        message = applied.message + (SUGGESTION_NOT_PARSED if parsed.failed else "")
        result = ReviewResult(row.plan_id, ReviewOutcome.IMPORTED, message, parsed.failed)
        return result, detail.id if applied.placed else None

    def _keep_levels(self, row: Suggestion, detail: RecipeDetail) -> None:
        """Store the card's AI levels for the imported recipe, so its slot shows them at once.

        ``detail`` is the one just cached: stored levels count only while ``date_updated``
        matches it. The caller commits.
        """
        ai = ai_only(recorded_levels(row.levels))
        if ai != RecipeLevels():
            ClassificationRepository(self._session).upsert_levels(
                {detail.id: (ai, detail.date_updated)}, self._clock.now()
            )

    def _ensure_imported(self, row: Suggestion) -> str | ReviewResult:
        """The stored slug, or import the URL and store its slug at once (ADR-018)."""
        if row.imported_slug is not None:
            return row.imported_slug
        title, plan_id = row.title, row.plan_id
        try:
            slug = self._client.create_from_url(row.url)
        except MealieError as exc:
            text = SUGGESTION_IMPORT_FAILED.format(title=title, error=exc.user_message)
            return ReviewResult(plan_id, ReviewOutcome.FAILED, text)
        self._suggestions.record_import(row.id, slug)
        self._session.commit()  # before any further call to Mealie (ADR-015, ADR-018)
        return slug

    def _read_back(self, row: Suggestion, slug: str) -> RecipeDetail | ReviewResult:
        """The imported recipe, or a result after storing why it could not be read (F47)."""
        try:
            return self._client.get_recipe(slug)
        except MealieError as exc:
            self._suggestions.record_readback_error(row.id, exc.user_message)
            self._session.commit()
            text = SUGGESTION_READBACK_FAILED.format(title=row.title, error=exc.user_message)
            return ReviewResult(row.plan_id, ReviewOutcome.READBACK_FAILED, text)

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

    def deny(self, suggestion_id: int, block_site: bool = False) -> ReviewResult | None:
        """Remember a pending suggestion's URL as denied for good; no slot changes (F07).

        ``block_site`` also puts the site on Always deny and denies the plan's other pending
        suggestions from it (F51).
        """
        row = self._suggestions.get(suggestion_id)
        if row is None:
            return None
        if row.status in ("approved", "auto_imported"):
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_DENY_AFTER_IMPORT)
        if row.status == "denied":
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_ALREADY_DENIED)
        if row.imported_slug is not None:  # in Mealie already, only not read back (F47)
            return ReviewResult(row.plan_id, ReviewOutcome.UNCHANGED, SUGGESTION_DENY_AFTER_IMPORT)
        site = list_site(row.url) if block_site else None
        if site is not None:
            return self._deny_and_block(row, site)
        self._mark_denied(row)
        self._session.commit()
        text = SUGGESTION_DENIED.format(title=row.title)
        return ReviewResult(row.plan_id, ReviewOutcome.DENIED, text)

    def _deny_and_block(self, row: Suggestion, site: str) -> ReviewResult:
        """Deny the row and the plan's other pending, unimported rows from ``site`` (F51)."""
        title, plan_id = row.title, row.plan_id
        others = [
            other
            for other in self._suggestions.for_plan(plan_id)
            if other.id != row.id
            and other.status == "pending"
            and other.imported_slug is None
            and domain_matches(site, url_host(other.url) or "")
        ]
        for target in (row, *others):
            self._mark_denied(target)
        self._sites.add(site, "deny")  # last: its commit is the one commit for the whole action
        text = SUGGESTION_DENIED_BLOCKED.format(title=title, site=site)
        return ReviewResult(plan_id, ReviewOutcome.DENIED, text)

    def _mark_denied(self, row: Suggestion) -> None:
        """Record the URL as denied and the suggestion as such; the caller commits."""
        self._denied.add(normalise_url(row.url) or row.url, self._clock.now())
        self._suggestions.set_status(row.id, "denied")

    def _ask(self, finder: RecipeUrlFinder, run: _Run, count: int) -> list[str]:
        exclude = sorted(e.domain for e in self._sites.list() if e.rule is SiteRuleKind.DENY)
        finder.avoid_dishes(sorted(run.dish_names))
        finder.prefer(run.preferences, run.meals)
        return finder.find_recipe_urls(sorted(run.plan_keys), count, exclude, sorted(run.seen))

    def _start(self, plan_id: int) -> _Run | None:
        plan = self._plans.get(plan_id)
        if plan is None:
            return None
        rows = self._plans.slots(plan_id)
        states = self._states(plan_id)
        settings = self._settings.get()
        library = self._library.cached()
        staple_keys = staple_set(settings.staples)
        stored_labels = None if self._classification is None else self._classification.labels()
        labels = {} if stored_labels is None else stored_labels.ingredients
        dish_names = set() if stored_labels is None else set(stored_labels.dish_names.values())
        resolved: dict[str, Mapping[str, int]] = {
            recipe.id: resolve(recipe.ingredient_keys, labels, staple_keys) for recipe in library
        }
        cooked = {s.recipe_id for s in states.values() if s.kind is SlotKind.RECIPE}
        # Kept apart from ``cooked``: counted meals add names, never preference points (F82).
        counted = tuple(
            resolved[meal.recipe_id] for meal in stored_counted(plan) if meal.recipe_id in resolved
        )
        plan_keys = frozenset().union(
            *(resolved.get(i or "", {}).keys() for i in cooked),
            *(names.keys() for names in counted),
        )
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
        preferences = tuple(Preference(value) for value in plan.preferences)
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
            preferences=preferences,
            meals=tuple(Meal(value) for value in plan.meals),
            points=_library_points(library, stored_labels, cooked, preferences),
            claimed=pending,
            counted=counted,
            dish_names=dish_names,
        )

    def _states(self, plan_id: int) -> dict[SlotKey, SlotState]:
        """The plan's slots as stored now."""
        return {(row.date, row.meal): _state(row) for row in self._plans.slots(plan_id)}

    def _process(
        self, run: _Run, urls: list[str], target: int, reporter: ProgressReporter
    ) -> str | None:
        """Run every URL through the pipeline; a Mealie auth or outage error stops the run."""
        for raw in urls:
            try:
                self._consider(run, raw)
            except MealieError as exc:
                return exc.user_message
            reporter.found(run.stored, target)
        return None

    def _consider(self, run: _Run, raw: str) -> None:
        url = normalise_url(raw)
        if url is None or url in run.seen:
            return
        run.seen.add(url)  # never fetched twice, and excluded from later searches even if dropped
        if not self._acceptable(run, url):
            return
        preview = self._scrape(url)
        if preview is None:
            return
        keys = ingredient_keys(preview.ingredients)
        if not preview.name.strip() or not keys:
            return
        title = preview.name.strip()
        dish = self._dish(run, title)
        if dish is not None and dish in run.dish_names:
            return  # the library has this dish; its URL stays in ``run.seen`` (ADR-020)
        fitted = self._fit(run, title, keys)
        if fitted is None:
            return
        fit, ai = fitted
        levels = _preview_levels(preview, ai)
        if poorly_matches(levels, run.preferences):
            return  # not stored or imported; its URL stays in ``run.seen`` (ADR-030)
        fit = replace(fit, points=preference_points(levels, run.preferences))
        choice = place(
            fit,
            list(run.states.values()),
            run.resolved,
            (),
            run.no_repeat_days,
            locked=run.claimed,
            points=run.points,
            counted=run.counted,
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
            levels=level_record(levels),
        )
        self._session.commit()  # before any further call to Mealie or the classifier (ADR-015)
        if self._sites.rule_for(host) is SiteRuleKind.ALLOW:
            self._auto_import(run, suggestion_id, names, choice.slot, dish)
            return
        run.stored += 1
        run.extend(names, title, choice.slot)

    def _dish(self, run: _Run, title: str) -> str | None:
        """The title's dish name; a failed request flags the plan's classification at once."""
        if self._classification is None:
            return None
        result = self._classification.name_dish(title)
        if result.failed:
            self._plans.mark_classification_failed(run.plan_id)
            self._session.commit()
        return result.name

    def _auto_import(
        self,
        run: _Run,
        suggestion_id: int,
        names: Mapping[str, int],
        key: SlotKey | None,
        dish: str | None,
    ) -> None:
        """Import an allow-listed suggestion at once; a placed one reloads the slots (F08).

        One whose read-back fails stays pending, claiming its slot like a suggestion (F47).
        """
        row = self._suggestions.get(suggestion_id)
        if row is None:
            return
        url, title = row.url, row.title
        result, recipe_id = self._import_and_apply(row, "auto_imported")
        if result.outcome is ReviewOutcome.FAILED:
            self._suggestions.delete(suggestion_id)
            self._session.commit()
            logger.warning("Auto-import dropped %s: %s", url, result.message)
            return
        run.stored += 1
        if dish is not None:
            run.dish_names.add(dish)  # imported, so a later page for it is the same dish
        if result.outcome is ReviewOutcome.READBACK_FAILED:
            logger.warning("Auto-import kept for review %s: %s", url, result.message)
            run.extend(names, title, key)
            return
        if recipe_id is None or result.unparsed:
            run.notes.append(result.message)
        if recipe_id is not None and key is not None:
            run.reload(self._states(run.plan_id), key, recipe_id, names)

    def _fit(
        self, run: _Run, title: str, keys: frozenset[str]
    ) -> tuple[SuggestionFit, RecipeLevels] | None:
        """The suggestion's names and meals with the AI's levels, or None when it is dropped
        (N2, C8).

        It is dropped when it is not a meal, fits none of the plan's meals, or has no
        non-staple ingredient. Without a provider, or when classification fails, it fits every
        meal.
        """
        meals: frozenset[Meal] | None = None
        labels = run.labels
        levels = RecipeLevels()
        if self._classification is not None:
            result = self._classification.classify_suggestion(title, sorted(keys))
            meals, levels = result.meals, result.levels
            labels = {**run.labels, **result.ingredients}
        names = resolve(keys, labels, run.staple_keys)
        if not names:
            return None
        if meals is None:
            return SuggestionFit(names, frozenset(Meal)), levels
        planned = {Meal(state.meal) for state in run.states.values()}
        if not meals & planned:
            return None
        return SuggestionFit(names, meals), levels

    def _acceptable(self, run: _Run, url: str) -> bool:
        """Whether no drop rule applies to the normalised URL before fetching."""
        host = url_host(url)
        if host is None or self._sites.rule_for(host) is SiteRuleKind.DENY:
            return False
        return not (self._denied.is_denied(url) or url in run.library_urls)

    def _scrape(self, url: str) -> ScrapePreview | None:
        """Mealie's preview, or None when the page is no recipe; other errors propagate."""
        try:
            return self._client.test_scrape(url)
        except MealieApiError:
            return None


def _library_points(
    library: Sequence[Recipe],
    labels: ClassificationResult | None,
    cooked: Collection[str | None],
    preferences: Sequence[Preference],
) -> dict[str, int]:
    """Preference points per recipe id, with the AI's levels filling Mealie's gaps (F76, F79).

    A planned recipe that is no longer cached scores as levels not known.
    """
    if not preferences:
        return {}
    recipes = library if labels is None else with_ai_levels(library, labels)
    points = {recipe.id: preference_points(recipe.levels, preferences) for recipe in recipes}
    unknown = preference_points(RecipeLevels(), preferences)
    for recipe_id in cooked:
        if recipe_id is not None:
            points.setdefault(recipe_id, unknown)
    return points


def _preview_levels(preview: ScrapePreview, ai: RecipeLevels) -> RecipeLevels:
    """The preview's levels: Mealie's figures first, the AI's for the rest (ADR-030)."""
    figures = preview.nutrition
    return merge_levels(mealie_levels(figures.calories, figures.protein), ai)


def _state(row: PlanSlot) -> SlotState:
    return SlotState(row.date, row.meal, SlotKind(row.kind), row.mealie_recipe_id, row.recipe_name)
