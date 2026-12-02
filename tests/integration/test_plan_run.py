"""``services/plan_run.py``: orchestration, step reporting and the run registry (ADR-015)."""

import datetime as dt
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.mealie import MealieAuthError, MealieClient
from mealie_manager.clock import FixedClock
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.domain.models import LeftoverMode, Meal, PlanRequest, ScrapePreview
from mealie_manager.services.plan_run import (
    PlanRunRegistry,
    RunKind,
    RunStatus,
    build_plan_service,
    build_suggestion_service,
    run_create,
    run_regenerate,
)
from mealie_manager.services.planning import PlanService
from mealie_manager.services.progress import RunStep, StepState
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.suggestion import SuggestionService
from tests.acceptance.helpers import add_page
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeClassifier, FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
REQUEST = PlanRequest(dt.date(2026, 12, 1), 1, 2, (Meal.DINNER,), LeftoverMode.NONE, seed=1)


@dataclass
class Recorder:
    """Keeps every report, and each step's latest state as the registry would show it."""

    calls: list[tuple[str, str]] = field(default_factory=list)
    states: dict[str, str] = field(default_factory=dict)
    messages: dict[str, str] = field(default_factory=dict)
    counts: list[tuple[int, int]] = field(default_factory=list)
    plan_id: int | None = None

    def _set(self, step: RunStep, state: str) -> None:
        self.calls.append((state, step.value))
        self.states[step.value] = state

    def start(self, step: RunStep) -> None:
        self._set(step, "running")

    def done(self, step: RunStep) -> None:
        if self.states.get(step.value) != "warning":
            self._set(step, "done")

    def skip(self, step: RunStep) -> None:
        self._set(step, "skipped")

    def warn(self, step: RunStep, message: str) -> None:
        self._set(step, "warning")
        self.messages[step.value] = message

    def found(self, count: int, target: int) -> None:
        self.counts.append((count, target))

    def planned(self, plan_id: int) -> None:
        self.plan_id = plan_id


@dataclass
class Env:
    session: Session
    client: MealieClient
    mealie: FakeMealie
    finder: FakeUrlFinder
    classifier: FakeClassifier
    providers: ProviderService
    clock: FixedClock

    def plans(self) -> PlanService:
        return build_plan_service(self.session, self.client, self.providers, self.clock)

    def suggestions(self) -> SuggestionService:
        service = build_suggestion_service(self.session, self.client, self.providers, self.clock)
        assert service is not None
        return service

    def create(self) -> tuple[int, Recorder]:
        recorder = Recorder()
        return run_create(self.plans(), self.suggestions(), REQUEST, recorder), recorder


@pytest.fixture
def env(
    tmp_path: Path,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    fake_classifier: FakeClassifier,
    clock: FixedClock,
) -> Iterator[Env]:
    path = tmp_path / "r.db"
    run_migrations(path)
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(fake_mealie, URL, "Web chicken", ["chicken", "rice"])
    fake_finder.urls = [URL]

    def finder(provider: str, api_key: str, model: str | None) -> FakeUrlFinder:
        fake_finder.model = model
        return fake_finder

    def classifier(provider: str, api_key: str, model: str | None) -> FakeClassifier:
        fake_classifier.model = model
        return fake_classifier

    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with make_session_factory(make_engine(path))() as session:
        providers = ProviderService(session, TEST_SECRET_KEY, finder, classifier)
        providers.link("anthropic", "sk-test", "m1")
        yield Env(session, client, fake_mealie, fake_finder, fake_classifier, providers, clock)
    client.close()


def test_a_create_run_reports_each_step_in_order_and_a_shortfall_is_done(env: Env) -> None:
    plan_id, recorder = env.create()
    assert recorder.calls == [
        ("running", "read"),
        ("done", "read"),
        ("running", "sort"),
        ("done", "sort"),
        ("running", "build"),
        ("done", "build"),
        ("running", "search"),
        ("done", "search"),
        ("running", "check"),
        ("done", "check"),
    ]
    assert recorder.plan_id == plan_id
    assert recorder.counts[0] == (0, 3)
    assert recorder.counts[-1] == (1, 3)
    assert env.plans().take_discovery_status(plan_id) == "Found 1 of 3 web recipes"
    assert env.plans().take_discovery_status(plan_id) is None


def test_nothing_pending_skips_sorting_without_a_request(env: Env) -> None:
    env.create()
    sent = len(env.classifier.requests)
    env.finder.urls = []
    recorder = Recorder()
    env.plans().create(REQUEST, recorder)
    assert recorder.states["sort"] == "skipped"
    assert len(env.classifier.requests) == sent


def test_a_follow_up_search_error_warns_search_and_leaves_check_done(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = env.finder.find_recipe_urls
    asked: list[int] = []

    def flaky(*args: object, **kwargs: object) -> list[str]:
        asked.append(1)
        if len(asked) > 1:
            raise LlmUnavailableError("Anthropic")
        return original(*args, **kwargs)  # type: ignore[arg-type]  # passed straight through

    monkeypatch.setattr(env.finder, "find_recipe_urls", flaky)
    _, recorder = env.create()
    assert recorder.states["search"] == "warning"
    assert recorder.states["check"] == "done"


def test_a_mealie_error_while_checking_warns_check(
    env: Env, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(url: str) -> ScrapePreview:
        raise MealieAuthError(401)

    monkeypatch.setattr(env.client, "test_scrape", refuse)
    _, recorder = env.create()
    assert recorder.states["search"] == "done"
    assert recorder.states["check"] == "warning"
    assert recorder.messages["check"] == MealieAuthError(401).user_message


def test_regenerate_skips_sorting_and_warns_building_when_classification_fails(env: Env) -> None:
    plan_id, _ = env.create()
    env.mealie.add_recipe("Beef stew", ["beef", "carrot"])
    env.classifier.fail = True
    recorder = Recorder()
    assert run_regenerate(env.plans(), env.suggestions(), plan_id, 2, recorder)
    assert recorder.states["sort"] == "skipped"
    assert recorder.states["build"] == "warning"
    assert recorder.messages["build"].startswith("Couldn't classify some recipes with Anthropic")
    assert "read" not in recorder.states
    assert recorder.plan_id == plan_id


def test_regenerating_an_unknown_plan_returns_false(env: Env) -> None:
    assert run_regenerate(env.plans(), env.suggestions(), 999, None) is False


def _states(registry: PlanRunRegistry, run_id: str) -> dict[RunStep, StepState]:
    run = registry.get(run_id)
    assert run is not None
    return {item.step: item.state for item in run.steps}


def test_only_one_run_is_active_at_a_time() -> None:
    registry = PlanRunRegistry()
    first, new = registry.start(RunKind.CREATE)
    again, new_again = registry.start(RunKind.CREATE)
    assert new
    assert not new_again
    assert again.id == first.id
    registry.finish(first.id)
    assert registry.start(RunKind.CREATE)[1]


def test_only_the_last_ten_ended_runs_are_kept() -> None:
    registry = PlanRunRegistry()
    ids = []
    for number in range(11):
        run, _ = registry.start(RunKind.CREATE)
        ids.append(run.id)
        if number % 2:
            registry.fail(run.id, "no")
        else:
            registry.finish(run.id)
    active, _ = registry.start(RunKind.CREATE)
    assert registry.get(ids[0]) is None
    assert all(registry.get(run_id) is not None for run_id in ids[1:])
    kept = registry.get(active.id)
    assert kept is not None
    assert kept.status is RunStatus.RUNNING


@pytest.mark.parametrize(
    ("started", "skipped", "failed"),
    [
        (RunStep.BUILD, (), RunStep.BUILD),
        (None, (RunStep.READ,), RunStep.SORT),
        (None, tuple(RunStep), RunStep.CHECK),
    ],
)
def test_fail_marks_the_running_else_first_waiting_else_last_step(
    started: RunStep | None, skipped: tuple[RunStep, ...], failed: RunStep
) -> None:
    registry = PlanRunRegistry()
    run, _ = registry.start(RunKind.CREATE)
    reporter = registry.reporter(run.id)
    for step in skipped:
        reporter.skip(step)
    if started is not None:
        reporter.start(started)
    registry.fail(run.id, "broken")
    states = _states(registry, run.id)
    assert [step for step, state in states.items() if state is StepState.FAILED] == [failed]


def test_done_keeps_a_warning_and_a_regenerate_run_has_no_read_step() -> None:
    registry = PlanRunRegistry()
    run, _ = registry.start(RunKind.REGENERATE, plan_id=4)
    reporter = registry.reporter(run.id)
    reporter.start(RunStep.READ)
    reporter.warn(RunStep.BUILD, "careful")
    reporter.done(RunStep.BUILD)
    states = _states(registry, run.id)
    assert RunStep.READ not in states
    assert states[RunStep.BUILD] is StepState.WARNING
    assert run.plan_id == 4
    assert (run.steps[0].step, run.steps[0].state) == (RunStep.SORT, StepState.SKIPPED)
    assert run.steps[1].step is RunStep.BUILD
    assert run.steps[1].state is StepState.WAITING  # the earlier snapshot did not change


def test_only_a_running_make_plan_run_names_a_plan_to_hide() -> None:
    registry = PlanRunRegistry()
    assert registry.active_create_plan_id() is None
    run, _ = registry.start(RunKind.CREATE)
    assert registry.active_create_plan_id() is None
    registry.reporter(run.id).planned(3)
    assert registry.active_create_plan_id() == 3
    registry.finish(run.id)
    assert registry.active_create_plan_id() is None
    registry.start(RunKind.REGENERATE, plan_id=3)
    assert registry.active_create_plan_id() is None
