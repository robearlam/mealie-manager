"""One orchestration of Make plan and Regenerate, and the background runs of it (ADR-015).

The synchronous routes call ``run_create`` and ``run_regenerate`` directly. The HTMX path starts
a run in ``PlanRunRegistry`` and hands ``execute_run`` to a launcher; the worker builds its own
session and clients.
"""

import logging
import secrets
import threading
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from enum import StrEnum

import httpx
from sqlalchemy.orm import Session, sessionmaker

from mealie_manager.clients.mealie import MealieClient, MealieError
from mealie_manager.clock import Clock
from mealie_manager.domain.models import PlanRequest
from mealie_manager.messages import RUN_FAILED
from mealie_manager.services.classification import ClassificationService
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from mealie_manager.services.progress import (
    NO_PROGRESS,
    ProgressReporter,
    RunStep,
    StepState,
)
from mealie_manager.services.providers import ClassifierFactory, FinderFactory, ProviderService
from mealie_manager.services.settings import MealieSettingsService
from mealie_manager.services.site_rules import SiteRulesService
from mealie_manager.services.suggestion import MAX_SEARCH_REQUESTS, SuggestionService

FINISHED_RUNS_KEPT = 10

logger = logging.getLogger(__name__)

type RunWork = Callable[[PlanService, SuggestionService | None, ProgressReporter], object]
type RunLauncher = Callable[[Callable[[], None]], None]


def _discover(
    finder: SuggestionService | None, plan_id: int, reporter: ProgressReporter
) -> str | None:
    """Queue web suggestions for the plan; the text to show, or None (F06, F34)."""
    if finder is None:
        reporter.skip(RunStep.SEARCH)
        reporter.skip(RunStep.CHECK)
        return None
    return finder.discover(plan_id, max_requests=MAX_SEARCH_REQUESTS, reporter=reporter).status


def run_create(
    plans: PlanService,
    finder: SuggestionService | None,
    request: PlanRequest,
    reporter: ProgressReporter = NO_PROGRESS,
) -> int:
    """Make the plan, look for web recipes and store their message; the new plan's id (N1).

    A ``MealieError`` that stops the plan propagates and nothing is stored.
    """
    plan_id = plans.create(request, reporter)
    reporter.planned(plan_id)
    plans.set_discovery_status(plan_id, _discover(finder, plan_id, reporter))
    return plan_id


def run_regenerate(
    plans: PlanService,
    finder: SuggestionService | None,
    plan_id: int,
    seed: int | None,
    reporter: ProgressReporter = NO_PROGRESS,
) -> bool:
    """Regenerate the plan and search again; False for an unknown plan (F10, N1).

    A ``MealieError`` from the regeneration changes nothing, the stored message included.
    """
    reporter.skip(RunStep.SORT)
    if not plans.regenerate(plan_id, seed, reporter):
        return False
    reporter.planned(plan_id)
    plans.set_discovery_status(plan_id, _discover(finder, plan_id, reporter))
    return True


def create_work(request: PlanRequest) -> RunWork:
    """The work of a Make plan run."""

    def work(
        plans: PlanService, finder: SuggestionService | None, reporter: ProgressReporter
    ) -> None:
        run_create(plans, finder, request, reporter)

    return work


def regenerate_work(plan_id: int, seed: int | None) -> RunWork:
    """The work of a Regenerate run."""

    def work(
        plans: PlanService, finder: SuggestionService | None, reporter: ProgressReporter
    ) -> None:
        run_regenerate(plans, finder, plan_id, seed, reporter)

    return work


class RunKind(StrEnum):
    CREATE = "create"
    REGENERATE = "regenerate"


class RunStatus(StrEnum):
    RUNNING = "running"
    FINISHED = "finished"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class StepView:
    step: RunStep
    state: StepState
    message: str | None = None


@dataclass(frozen=True, slots=True)
class RunView:
    """A snapshot of a run; ``found`` and ``target`` count the web recipes."""

    id: str
    kind: RunKind
    status: RunStatus
    plan_id: int | None
    steps: tuple[StepView, ...]
    found: int | None = None
    target: int | None = None


@dataclass(slots=True)
class _Run:
    id: str
    kind: RunKind
    plan_id: int | None
    steps: dict[RunStep, StepView]
    status: RunStatus = RunStatus.RUNNING
    found: int | None = None
    target: int | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)

    def view(self) -> RunView:
        return RunView(
            self.id,
            self.kind,
            self.status,
            self.plan_id,
            tuple(self.steps.values()),
            self.found,
            self.target,
        )


class _RegistryReporter:
    """Write into one run under the registry's lock; steps the run does not list are ignored."""

    def __init__(self, run: _Run) -> None:
        self._run = run

    def _set(self, step: RunStep, state: StepState, message: str | None = None) -> None:
        with self._run.lock:
            if step in self._run.steps:
                self._run.steps[step] = StepView(step, state, message)

    def start(self, step: RunStep) -> None:
        self._set(step, StepState.RUNNING)

    def done(self, step: RunStep) -> None:
        with self._run.lock:
            current = self._run.steps.get(step)
            if current is not None and current.state is not StepState.WARNING:
                self._run.steps[step] = StepView(step, StepState.DONE)

    def skip(self, step: RunStep) -> None:
        self._set(step, StepState.SKIPPED)

    def warn(self, step: RunStep, message: str) -> None:
        self._set(step, StepState.WARNING, message)

    def found(self, count: int, target: int) -> None:
        with self._run.lock:
            self._run.found, self._run.target = count, target

    def planned(self, plan_id: int) -> None:
        with self._run.lock:
            self._run.plan_id = plan_id


class PlanRunRegistry:
    """The runs held in memory: one active at a time, the last ten ended ones kept.

    One lock, shared with every run, guards all of it; callers only ever get snapshots.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._runs: dict[str, _Run] = {}
        self._ended: list[str] = []

    def start(self, kind: RunKind, plan_id: int | None = None) -> tuple[RunView, bool]:
        """The active run and False when one is running, else a new run and True."""
        with self._lock:
            for run in self._runs.values():
                if run.status is RunStatus.RUNNING:
                    return run.view(), False
            steps = {
                step: StepView(step, StepState.WAITING)
                for step in RunStep
                if kind is RunKind.CREATE or step is not RunStep.READ
            }
            if kind is RunKind.REGENERATE:
                # Regenerate never sorts as a step of its own; the first overlay says so.
                steps[RunStep.SORT] = StepView(RunStep.SORT, StepState.SKIPPED)
            run = _Run(secrets.token_urlsafe(), kind, plan_id, steps, lock=self._lock)
            self._runs[run.id] = run
            return run.view(), True

    def get(self, run_id: str) -> RunView | None:
        with self._lock:
            run = self._runs.get(run_id)
            return None if run is None else run.view()

    def active_create_plan_id(self) -> int | None:
        """The plan of the Make plan run still running, once it has stored one."""
        with self._lock:
            for run in self._runs.values():
                if run.status is RunStatus.RUNNING and run.kind is RunKind.CREATE:
                    return run.plan_id
            return None

    def reporter(self, run_id: str) -> ProgressReporter:
        with self._lock:
            return _RegistryReporter(self._runs[run_id])

    def finish(self, run_id: str) -> None:
        with self._lock:
            self._end(self._runs[run_id], RunStatus.FINISHED)

    def fail(self, run_id: str, message: str) -> None:
        """Fail the running step, else the first waiting one, else the last."""
        with self._lock:
            run = self._runs[run_id]
            steps = list(run.steps.values())
            failed = next(
                (
                    view
                    for state in (StepState.RUNNING, StepState.WAITING)
                    for view in steps
                    if view.state is state
                ),
                steps[-1],
            )
            run.steps[failed.step] = StepView(failed.step, StepState.FAILED, message)
            self._end(run, RunStatus.FAILED)

    def _end(self, run: _Run, status: RunStatus) -> None:
        """Record the outcome and drop the oldest ended runs; the caller holds the lock."""
        run.status = status
        self._ended.append(run.id)
        while len(self._ended) > FINISHED_RUNS_KEPT:
            del self._runs[self._ended.pop(0)]


def launch_in_thread(job: Callable[[], None]) -> None:
    threading.Thread(target=job, daemon=True).start()


def build_plan_service(
    session: Session, client: MealieClient | None, providers: ProviderService, clock: Clock
) -> PlanService:
    return PlanService(
        session,
        LibraryService(session, client),
        clock,
        client,
        classification=ClassificationService(session, providers, clock),
    )


def build_suggestion_service(
    session: Session, client: MealieClient | None, providers: ProviderService, clock: Clock
) -> SuggestionService | None:
    """The discovery and review service, or None when Mealie is not connected."""
    if client is None:
        return None
    return SuggestionService(
        session,
        client,
        providers,
        LibraryService(session, client),
        SiteRulesService(session),
        clock,
        classification=ClassificationService(session, providers, clock),
    )


@dataclass(frozen=True)
class RunEnvironment:
    """What a worker needs to build its own session, clients and services."""

    session_factory: sessionmaker[Session]
    secret_key: str
    mealie_transport: httpx.BaseTransport | None
    finder_factory: FinderFactory
    classifier_factory: ClassifierFactory
    clock: Clock


def _perform(env: RunEnvironment, reporter: ProgressReporter, work: RunWork) -> None:
    with env.session_factory() as session:
        providers = ProviderService(
            session, env.secret_key, env.finder_factory, env.classifier_factory
        )
        connection = MealieSettingsService(
            session, env.secret_key, env.mealie_transport
        ).connection()
        context: AbstractContextManager[MealieClient | None] = (
            nullcontext(None)
            if connection is None
            else MealieClient(connection.base_url, connection.api_key, env.mealie_transport)
        )
        with context as client:
            if providers.active_name() is None:
                for step in (RunStep.SORT, RunStep.SEARCH, RunStep.CHECK):
                    reporter.skip(step)
            work(
                build_plan_service(session, client, providers, env.clock),
                build_suggestion_service(session, client, providers, env.clock),
                reporter,
            )


def execute_run(env: RunEnvironment, registry: PlanRunRegistry, run_id: str, work: RunWork) -> None:
    """The job body: do the work and record how the run ended."""
    try:
        _perform(env, registry.reporter(run_id), work)
    except MealieError as exc:
        registry.fail(run_id, exc.user_message)
    except Exception as exc:  # the top of the worker thread (ADR-015)
        # The type only: a message or traceback could carry a key or reply text.
        logger.error("Plan run failed: error=%s", type(exc).__name__)
        registry.fail(run_id, RUN_FAILED)
    else:
        registry.finish(run_id)
