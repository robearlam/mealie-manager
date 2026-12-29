"""Web discovery for a generated plan: drops, placement, outages (F06)."""

import datetime as dt
import sqlite3
from collections.abc import Iterator, Sequence
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.mealie import MealieAuthError, MealieClient
from mealie_manager.clock import FixedClock
from mealie_manager.db.models import (
    AppSettings,
    Plan,
    PlanSlot,
    RecipeAiLevels,
    RecipeCache,
    Suggestion,
)
from mealie_manager.db.repositories import DeniedUrlRepository
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.levels import Preference
from mealie_manager.domain.models import (
    IngredientUpdate,
    LeftoverMode,
    Meal,
    MealplanEntry,
    NamedRef,
    ParsedIngredient,
    PlanRequest,
    RecipeLabels,
    RecipeToClassify,
    ScrapePreview,
    SlotKind,
)
from mealie_manager.services.classification import ClassificationService
from mealie_manager.services.denied_urls import DeniedUrlsService
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.site_rules import SiteRulesService
from mealie_manager.services.suggestion import SuggestionService, _Run
from tests.acceptance.helpers import add_page
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeClassifier, FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie, FakeRecipe, ScrapeResult

URL = "https://www.bbcgoodfood.com/recipes/chicken-rice-bowl"
URL2 = "https://www.seriouseats.com/chicken-pepper-skillet"
URL3 = "https://www.simplyrecipes.com/rice-and-peppers"


class Flaky(MealieClient):
    """A client whose second scrape fails with an auth error."""

    scrapes = 0

    def test_scrape(self, url: str) -> ScrapePreview:
        self.scrapes += 1
        if self.scrapes > 1:
            raise MealieAuthError(401)
        return super().test_scrape(url)


class Down(FakeUrlFinder):
    def find_recipe_urls(
        self, ingredients: object, count: int, exclude_domains: object, exclude_urls: object = ()
    ) -> list[str]:
        raise LlmUnavailableError("Anthropic")


class Env:
    def __init__(
        self,
        session: Session,
        mealie: FakeMealie,
        finder: FakeUrlFinder,
        client: MealieClient,
        clock: FixedClock,
    ) -> None:
        self.session = session
        self.mealie = mealie
        self.finder = finder
        self.client = client
        self.clock = clock
        self.providers = ProviderService(session, TEST_SECRET_KEY, self._factory)
        self.sites = SiteRulesService(session)

    def _factory(self, provider: str, api_key: str, model: str | None) -> FakeUrlFinder:
        self.finder.provider, self.finder.api_key, self.finder.model = provider, api_key, model
        return self.finder

    def link(self) -> None:
        self.providers.link("anthropic", "sk-test", "m1")

    def service(self, client: MealieClient | None = None) -> SuggestionService:
        client = client or self.client
        return SuggestionService(
            self.session,
            client,
            self.providers,
            LibraryService(self.session, client),
            self.sites,
            self.clock,
        )

    def plan(self, days: int = 1, leftovers: LeftoverMode = LeftoverMode.NONE) -> int:
        library = LibraryService(self.session, self.client)
        request = PlanRequest(dt.date(2026, 12, 1), days, 2, (Meal.DINNER,), leftovers, seed=1)
        return PlanService(self.session, library, self.clock, self.client).create(request)

    def count(self, value: int) -> None:
        self.session.execute(update(AppSettings).values(suggestion_count=value))
        self.session.commit()

    def rows(self) -> list[Suggestion]:
        self.session.expire_all()
        return list(self.session.scalars(select(Suggestion).order_by(Suggestion.id)).all())

    def scrapes(self) -> list[httpx.Request]:
        return [r for r in self.mealie.requests if r.url.path.endswith("test-scrape-url")]


@pytest.fixture
def env(
    tmp_path: Path, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder, clock: FixedClock
) -> Iterator[Env]:
    path = tmp_path / "t.db"
    run_migrations(path)
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with make_session_factory(make_engine(path))() as session:
        found = Env(session, fake_mealie, fake_finder, client, clock)
        found.link()
        yield found
    client.close()


class ClassifiedEnv(Env):
    """An ``Env`` whose providers also classify, and whose service uses classification."""

    classifier: FakeClassifier

    def attach(self, classifier: FakeClassifier) -> None:
        self.classifier = classifier

        def factory(provider: str, api_key: str, model: str | None) -> FakeClassifier:
            classifier.provider, classifier.api_key, classifier.model = provider, api_key, model
            return classifier

        self.providers = ProviderService(self.session, TEST_SECRET_KEY, self._factory, factory)

    def service(self, client: MealieClient | None = None) -> SuggestionService:
        client = client or self.client
        return SuggestionService(
            self.session,
            client,
            self.providers,
            LibraryService(self.session, client),
            self.sites,
            self.clock,
            classification=ClassificationService(self.session, self.providers, self.clock),
        )


@pytest.fixture
def cenv(
    tmp_path: Path,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    fake_classifier: FakeClassifier,
    clock: FixedClock,
) -> Iterator[ClassifiedEnv]:
    path = tmp_path / "c.db"
    run_migrations(path)
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with make_session_factory(make_engine(path))() as session:
        found = ClassifiedEnv(session, fake_mealie, fake_finder, client, clock)
        found.attach(fake_classifier)
        found.link()
        yield found
    client.close()


def _suggestion_requests(env: ClassifiedEnv) -> list[tuple[str, ...]]:
    return [r.items for r in env.classifier.requests if r.kind == "recipes" and r.items == ("Web",)]


def test_not_a_meal_suggestion_is_dropped(cenv: ClassifiedEnv) -> None:
    cenv.mealie.add_recipe("Chicken", ["chicken", "rice"])
    add_page(cenv.mealie, URL, "Web", ["chocolate", "flour"])
    cenv.classifier.meal_fit("Web")
    assert _run(cenv, [URL]) == 0
    assert cenv.rows() == []


def test_suggestion_fitting_no_plan_meal_is_dropped_and_a_fitting_one_kept(
    cenv: ClassifiedEnv,
) -> None:
    cenv.mealie.add_recipe("Chicken", ["chicken", "rice"])
    add_page(cenv.mealie, URL, "Web", ["flour", "milk"])
    cenv.classifier.meal_fit("Web", "breakfast")
    assert _run(cenv, [URL]) == 0
    cenv.classifier.meal_fit("Web", "dinner")
    assert _run(cenv, [URL]) == 1


def test_one_classify_request_per_scraped_suggestion(cenv: ClassifiedEnv) -> None:
    cenv.mealie.add_recipe("Chicken", ["chicken", "rice"])
    add_page(cenv.mealie, URL, "Web", ["chicken", "milk"])
    assert _run(cenv, [URL]) == 1
    assert len(_suggestion_requests(cenv)) == 1


def test_classification_failure_keeps_the_suggestion(cenv: ClassifiedEnv) -> None:
    cenv.mealie.add_recipe("Chicken", ["chicken", "rice"])
    add_page(cenv.mealie, URL, "Web", ["chicken", "milk"])
    cenv.classifier.fail = True
    assert _run(cenv, [URL]) == 1


def test_canonical_names_drive_the_swap_target(cenv: ClassifiedEnv) -> None:
    cenv.mealie.add_recipe("Stir-fry", ["2 chicken breasts, diced", "rice"])
    beef = cenv.mealie.add_recipe("Beef stew", ["beef", "carrot"])
    add_page(cenv.mealie, URL, "Web", ["chicken breast", "egg"])
    cenv.classifier.label("chicken breast", "chicken breast", True)
    cenv.finder.urls = [URL]
    plan_id = cenv.plan(2)
    ClassificationService(cenv.session, cenv.providers, cenv.clock).classify()
    assert cenv.service().discover(plan_id).stored == 1
    (row,) = cenv.rows()
    target = cenv.session.get(PlanSlot, row.target_slot_id)
    assert row.placement == "swap"
    assert target is not None
    assert target.mealie_recipe_id == beef.id


def test_no_classify_request_without_a_provider(
    tmp_path: Path, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder, clock: FixedClock
) -> None:
    path = tmp_path / "n.db"
    run_migrations(path)
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with make_session_factory(make_engine(path))() as session:
        bare = Env(session, fake_mealie, fake_finder, client, clock)
        classifier = FakeClassifier()
        bare.providers = ProviderService(
            session, TEST_SECRET_KEY, bare._factory, lambda *_: classifier
        )
        service = ClassificationService(session, bare.providers, clock)
        assert service.classify_suggestion("Web", ["rice"]).meals is None
        assert classifier.requests == []
    client.close()


def _chicken(env: Env) -> None:
    env.mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])


def _run(env: Env, urls: list[str], days: int = 1) -> int:
    env.finder.urls = list(urls)
    return env.service().discover(env.plan(days)).stored


def test_valid_url_is_stored_as_pending(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Chicken rice bowl", ["Chicken", "rice", "salt"])
    assert _run(env, [URL]) == 1
    (row,) = env.rows()
    assert (row.url, row.domain, row.title, row.status) == (
        URL,
        "www.bbcgoodfood.com",
        "Chicken rice bowl",
        "pending",
    )
    assert row.ingredients == sorted(row.ingredients)
    assert {"chicken", "rice"} <= set(row.ingredients)
    assert env.mealie.writes == []


def test_non_http_urls_are_dropped_before_any_fetch(env: Env) -> None:
    _chicken(env)
    assert _run(env, ["ftp://example.com/a", "not a url", ""]) == 0
    assert env.scrapes() == []


def test_denied_domain_is_dropped_before_any_fetch(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Dish", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "deny")
    assert _run(env, [URL]) == 0
    assert env.scrapes() == []


def test_denied_url_is_dropped(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Dish", ["chicken", "rice"])
    DeniedUrlRepository(env.session).add(URL, dt.datetime(2026, 11, 1, tzinfo=dt.UTC))
    env.session.commit()
    assert _run(env, [URL]) == 0
    assert env.scrapes() == []


def test_duplicate_in_one_reply_is_fetched_once(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Dish", ["chicken", "rice"])
    assert _run(env, [URL, URL + "/", URL + "?utm_source=x"]) == 1
    assert len(env.scrapes()) == 1


def test_url_already_stored_on_the_plan_is_dropped(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Dish", ["chicken", "rice"])
    env.finder.urls = [URL]
    plan_id = env.plan()
    service = env.service()
    assert service.discover(plan_id).stored == 1
    assert service.discover(plan_id).stored == 0
    assert len(env.rows()) == 1


@pytest.mark.parametrize("org_url", [URL, URL + "/"])
def test_library_org_url_is_dropped(env: Env, org_url: str) -> None:
    env.mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"], org_url=org_url)
    add_page(env.mealie, URL, "Dish", ["chicken", "rice"])
    assert _run(env, [URL]) == 0
    assert env.scrapes() == []


def test_scrape_failure_is_dropped(env: Env) -> None:
    _chicken(env)
    assert _run(env, ["https://example.com/about"]) == 0
    assert len(env.scrapes()) == 1


def test_page_without_ingredients_is_dropped(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Dish", [])
    assert _run(env, [URL]) == 0


def test_no_shared_key_and_no_empty_slot_is_an_extra_option(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Tofu", ["tofu"])
    assert _run(env, [URL]) == 1
    (row,) = env.rows()
    assert (row.placement, row.target_slot_id) == ("none", None)


def test_only_a_shared_staple_does_not_raise_reuse(env: Env) -> None:
    env.mealie.add_recipe("Chicken", ["chicken", "salt"])
    env.mealie.add_recipe("Beef", ["beef", "salt"])
    add_page(env.mealie, URL, "Tofu", ["tofu", "salt"])
    assert _run(env, [URL], days=2) == 1
    (row,) = env.rows()
    assert row.placement == "none"


def test_empty_slots_are_filled_in_order(env: Env) -> None:
    env.mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"])
    plan_id = env.plan(days=3)
    env.finder.urls = [URL, URL2, URL3]
    assert env.service().discover(plan_id).stored == 3
    slots = {row.id: row for row in env.session.scalars(select(PlanSlot)).all()}
    empties = sorted((row.date, row.id) for row in slots.values() if row.kind == "empty")
    rows = env.rows()
    fills = [row for row in rows if row.placement == "fill"]
    assert [row.target_slot_id for row in fills] == [sid for _, sid in empties]
    assert len({row.target_slot_id for row in fills}) == len(fills) == 2
    assert rows[-1].placement in {"swap", "none"}


def test_second_suggestion_never_takes_the_slot_of_the_first(env: Env) -> None:
    _chicken(env)
    env.mealie.add_recipe("Beef stew", ["beef", "carrot"])
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"])
    assert _run(env, [URL, URL2, URL3], days=2) == 3
    rows = env.rows()
    beef = env.session.scalars(select(PlanSlot).where(PlanSlot.recipe_name == "Beef stew")).one()
    assert (rows[0].placement, rows[0].target_slot_id) == ("swap", beef.id)
    targets = [r.target_slot_id for r in rows if r.target_slot_id is not None]
    assert len(targets) == len(set(targets))


def test_finder_is_called_once_with_count_and_keys(env: Env) -> None:
    env.mealie.add_recipe("Chicken", ["chicken", "salt", "rice"])
    env.sites.add("allrecipes.com", "deny")
    env.sites.add("example.org", "allow")
    plan_id = env.plan(days=2)  # one recipe, one empty slot
    env.service().discover(plan_id)
    (call,) = env.finder.calls
    assert call.count == 3 + 1
    assert call.ingredients == ("chicken", "rice")
    assert call.excluded_domains == ("allrecipes.com",)


def test_finder_is_not_called_without_a_provider(env: Env) -> None:
    _chicken(env)
    env.providers.delete("anthropic")
    result = env.service().discover(env.plan())
    assert (result.asked, result.stored, result.status) == (0, 0, None)
    assert env.finder.calls == []


def test_finder_is_not_called_when_count_zero_and_no_empties(env: Env) -> None:
    _chicken(env)
    env.count(0)
    result = env.service().discover(env.plan())
    assert result.asked == 0
    assert env.finder.calls == []


def test_count_zero_still_asks_for_empty_slots(env: Env) -> None:
    _chicken(env)
    env.count(0)
    result = env.service().discover(env.plan(days=3))
    assert result.asked == 2
    assert env.finder.calls[0].count == 2


def test_finder_is_not_called_for_a_missing_plan(env: Env) -> None:
    assert env.service().discover(999).asked == 0
    assert env.finder.calls == []


def test_rejected_key_gives_a_status_and_no_rows(env: Env) -> None:
    _chicken(env)
    env.finder.rejected_keys = {"sk-test"}
    result = env.service().discover(env.plan())
    assert result.status == "Anthropic rejected the API key"
    assert env.rows() == []


def test_unavailable_provider_gives_a_status_and_no_rows(env: Env) -> None:
    _chicken(env)
    down = Down(provider="anthropic")
    env.finder = down
    result = env.service().discover(env.plan())
    assert result.status == "Anthropic is unavailable"
    assert env.rows() == []
    assert env.session.scalars(select(PlanSlot)).all()


def test_mealie_auth_error_keeps_earlier_rows(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    env.finder.urls = [URL, URL2]
    flaky = Flaky(env.mealie.base_url, env.mealie.api_key, env.mealie.transport)
    result = env.service(flaky).discover(env.plan())
    assert result.stored == 1
    assert result.status == "Mealie rejected the API key (401)"
    assert len(env.rows()) == 1


def test_unlisted_domain_is_pending_and_nothing_is_written(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    assert _run(env, [URL]) == 1
    assert env.rows()[0].status == "pending"
    assert env.mealie.writes == []
    assert _creates(env) == []


def test_allow_listed_subdomain_is_imported_and_placed(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    assert _run(env, [URL], days=2) == 1
    (row,) = env.rows()
    recipe = next(r for r in env.mealie.recipes if r.org_url == URL)
    assert (row.status, row.mealie_recipe_id) == ("auto_imported", recipe.id)
    assert _slot(env, row.target_slot_id).mealie_recipe_id == recipe.id
    assert "One" in _cached_names(env)


def test_allow_listed_import_refused_by_variety_stays_imported_unplaced(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    predicted = f"rcp-{env.mealie._counter + 1:08d}-0000-4000-8000-000000000000"
    env.finder.urls = [URL]
    plan_id = env.plan(2)
    env.session.execute(
        update(PlanSlot).where(PlanSlot.kind == "recipe").values(mealie_recipe_id=predicted)
    )
    env.session.commit()
    result = env.service().discover(plan_id)
    (row,) = env.rows()
    assert row.status == "auto_imported"
    assert _slot(env, row.target_slot_id).kind == "empty"
    assert result.status is not None
    assert "no-repeat rule" in result.status
    assert any(r.org_url == URL for r in env.mealie.recipes)


def test_allow_listed_import_failure_drops_the_url_and_continues(
    env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.mealie.fail_import_on(URL)
    env.finder.urls = [URL, URL2]
    with caplog.at_level("WARNING"):
        result = env.service().discover(env.plan(3))
    assert result.status is None
    assert [row.url for row in env.rows()] == [URL2]
    assert URL in caplog.text
    assert "sk-test" not in caplog.text


def test_allow_listed_read_back_failure_is_kept_pending_and_claims_its_slot(
    env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.mealie.fail_detail_on("one")
    env.finder.urls = [URL, URL2]
    with caplog.at_level("WARNING"):
        result = env.service().discover(env.plan(2))
    first, second = env.rows()
    assert (first.url, first.status, first.imported_slug) == (URL, "pending", "one")
    assert first.readback_error == "Mealie returned an error (500)"
    assert first.mealie_recipe_id is None
    assert first.target_slot_id is not None
    assert (result.stored, result.status) == (2, None)
    assert second.url == URL2
    assert second.target_slot_id != first.target_slot_id
    assert _slot(env, first.target_slot_id).kind == "empty"
    assert len(_creates(env)) == 1
    assert URL in caplog.text
    assert "sk-test" not in caplog.text


def test_find_more_keeps_an_unread_import_claimed(env: Env) -> None:
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.mealie.fail_detail_on("one")
    env.finder.urls = [URL]
    plan_id = env.plan(2)
    env.service().discover(plan_id)
    (before,) = env.rows()
    kept = (before.status, before.imported_slug, before.readback_error, before.target_slot_id)
    env.finder.urls = [URL, URL2]
    env.service().discover(plan_id)
    first, second = env.rows()
    assert (first.status, first.imported_slug, first.readback_error, first.target_slot_id) == kept
    assert second.url == URL2
    assert second.target_slot_id != first.target_slot_id
    assert len(_creates(env)) == 1


def test_denied_domain_is_never_imported_even_if_a_parent_is_allowed(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.sites.add("bbcgoodfood.com", "deny")
    assert _run(env, [URL]) == 0
    assert env.scrapes() == []
    assert _creates(env) == []


@pytest.mark.parametrize("auto", [False, True])
def test_approve_and_auto_import_share_the_placement_texts(env: Env, auto: bool) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    if auto:
        env.sites.add("bbcgoodfood.com", "allow")
    plan_id, row = _proposed_or_auto(env, auto)
    assert row.status == ("auto_imported" if auto else "pending")
    if not auto:
        result = env.service().approve(row.id)
        assert result is not None
        message = result.message
    else:
        message = f"Imported One and added it to {_slot(env, row.target_slot_id).date} dinner"
    assert message == f"Imported One and added it to {_slot(env, row.target_slot_id).date} dinner"
    assert _slot(env, row.target_slot_id).kind == "recipe"
    assert plan_id


def _proposed_or_auto(env: Env, auto: bool) -> tuple[int, Suggestion]:
    env.finder.urls = [URL]
    plan_id = env.plan(2)
    env.service().discover(plan_id)
    return plan_id, env.rows()[0]


def test_auto_imported_suggestion_cannot_be_approved_or_denied(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    _, row = _proposed_or_auto(env, True)
    before = len(env.mealie.requests)
    approved = env.service().approve(row.id)
    denied = env.service().deny(row.id)
    assert approved is not None
    assert denied is not None
    assert (approved.outcome.value, denied.outcome.value) == ("unchanged", "unchanged")
    assert len(env.mealie.requests) == before


def test_only_urls_are_kept_from_the_reply(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.finder.reply_text = "Here is a great recipe SECRETPROSE"
    assert _run(env, [URL]) == 1
    (row,) = env.rows()
    values = [row.url, row.domain, row.title, row.status, row.placement, *row.ingredients]
    assert not any("SECRETPROSE" in str(value) for value in values)


# -- approve and deny (F07) ---------------------------------------------------------------------


class AuthFails(MealieClient):
    """A client whose import is rejected."""

    def create_from_url(self, url: str) -> str:
        raise MealieAuthError(401)


class HistoryFails(MealieClient):
    """A client that imports fine but cannot read the meal plan."""

    def mealplans(self, start: dt.date, end: dt.date) -> tuple[MealplanEntry, ...]:
        raise MealieAuthError(401)


def _proposed(env: Env, days: int = 2, url: str = URL) -> tuple[int, Suggestion]:
    _chicken(env)
    add_page(env.mealie, url, "Chicken rice bowl", ["chicken", "rice"])
    env.finder.urls = [url]
    plan_id = env.plan(days)
    assert env.service().discover(plan_id).stored == 1
    return plan_id, env.rows()[0]


def _slot(env: Env, slot_id: int | None) -> PlanSlot:
    env.session.expire_all()
    found = env.session.get(PlanSlot, slot_id)
    assert found is not None
    return found


def _imported(env: Env) -> FakeRecipe:
    return next(r for r in env.mealie.recipes if r.org_url == URL)


def _creates(env: Env) -> list[httpx.Request]:
    return [r for r in env.mealie.requests if r.url.path.endswith("create/url")]


def _cached_names(env: Env) -> list[str]:
    return [r.name for r in LibraryService(env.session, env.client).cached()]


def test_approve_fills_the_empty_slot_and_caches_the_recipe(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    assert row.placement == "fill"
    result = env.service().approve(row.id)
    assert result is not None
    assert result.outcome.value == "imported"
    assert result.message == (
        f"Imported Chicken rice bowl and added it to {_slot(env, target).date} dinner"
    )
    recipe = _imported(env)
    (stored,) = env.rows()
    assert (stored.status, stored.mealie_recipe_id) == ("approved", recipe.id)
    slot = _slot(env, target)
    assert (slot.kind, slot.mealie_recipe_id) == ("recipe", recipe.id)
    assert "Chicken rice bowl" in _cached_names(env)
    assert len(_creates(env)) == 1


def test_approve_swaps_a_cooked_slot(env: Env) -> None:
    env.mealie.add_recipe("Beef stew", ["beef", "carrot"])
    _, row = _proposed(env, days=2)
    target = row.target_slot_id
    assert row.placement == "swap"
    old = _slot(env, target).mealie_recipe_id
    env.service().approve(row.id)
    slot = _slot(env, target)
    assert slot.mealie_recipe_id == _imported(env).id
    assert slot.mealie_recipe_id != old


def test_approve_leaves_a_slot_the_user_changed(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    env.session.execute(
        update(PlanSlot)
        .where(PlanSlot.id == target)
        .values(kind="recipe", mealie_recipe_id="other", recipe_name="Other")
    )
    env.session.commit()
    result = env.service().approve(row.id)
    assert result is not None
    assert "has changed" in result.message
    assert env.rows()[0].status == "approved"
    assert _slot(env, target).mealie_recipe_id == "other"
    assert _imported(env).name == "Chicken rice bowl"


def test_approve_refused_by_the_variety_rule_keeps_the_slot(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    predicted = f"rcp-{env.mealie._counter + 1:08d}-0000-4000-8000-000000000000"
    env.session.execute(
        update(PlanSlot).where(PlanSlot.kind == "recipe").values(mealie_recipe_id=predicted)
    )
    env.session.commit()
    result = env.service().approve(row.id)
    assert result is not None
    assert "no-repeat rule" in result.message
    assert _imported(env).id == predicted
    assert env.rows()[0].status == "approved"
    assert _slot(env, target).kind == "empty"


def test_approve_without_a_target_is_imported_but_unplaced(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    env.session.execute(update(Suggestion).values(target_slot_id=None))
    env.session.commit()
    result = env.service().approve(row.id)
    assert result is not None
    assert result.message == "Imported Chicken rice bowl. Pick it from a slot's options"
    assert env.rows()[0].status == "approved"
    assert _slot(env, target).kind == "empty"


def test_approve_with_placement_none_never_touches_a_slot(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    env.session.execute(update(Suggestion).values(placement="none"))
    env.session.commit()
    result = env.service().approve(row.id)
    assert result is not None
    assert "has changed" in result.message
    assert _slot(env, target).kind == "empty"
    assert env.rows()[0].status == "approved"


def test_approving_twice_makes_no_second_request(env: Env) -> None:
    _, row = _proposed(env)
    service = env.service()
    service.approve(row.id)
    before = len(env.mealie.requests)
    again = service.approve(row.id)
    assert again is not None
    assert (again.outcome.value, again.message) == ("unchanged", "Already imported")
    assert len(env.mealie.requests) == before


def test_unknown_id_gives_none(env: Env) -> None:
    assert env.service().approve(999) is None
    assert env.service().deny(999) is None


def _assert_still_pending(env: Env, target: int | None) -> None:
    (stored,) = env.rows()
    assert (stored.status, stored.mealie_recipe_id) == ("pending", None)
    assert (stored.imported_slug, stored.readback_error) == (None, None)
    assert _slot(env, target).kind == "empty"
    assert _cached_names(env) == ["Chicken stir-fry"]


def test_import_refused_by_mealie_leaves_the_suggestion_pending(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    del env.mealie.pages[URL]
    result = env.service().approve(row.id)
    assert result is not None
    assert result.outcome.value == "failed"
    assert result.message == "Could not import Chicken rice bowl: Mealie returned an error (400)"
    _assert_still_pending(env, target)


def test_import_blocked_as_local_leaves_the_suggestion_pending(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    env.mealie.mark_local("www.bbcgoodfood.com")
    result = env.service().approve(row.id)
    assert result is not None
    assert result.message.endswith("Mealie returned an error (500)")
    _assert_still_pending(env, target)


def test_import_with_a_rejected_key_leaves_the_suggestion_pending(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    broken = AuthFails(env.mealie.base_url, env.mealie.api_key, env.mealie.transport)
    result = env.service(broken).approve(row.id)
    assert result is not None
    assert result.message.endswith("Mealie rejected the API key (401)")
    _assert_still_pending(env, target)


READBACK = (
    "Imported Chicken rice bowl, but couldn't read it back from Mealie: {error}."
    " Approve again to finish"
)


def _read_back_failed(env: Env, row: Suggestion, status: int = 500) -> None:
    env.mealie.fail_detail_on("chicken-rice-bowl", status=status)
    result = env.service().approve(row.id)
    assert result is not None
    assert result.outcome.value == "readback_failed"


def test_failed_read_back_stores_the_slug_and_keeps_the_suggestion_pending(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    env.mealie.fail_detail_on("chicken-rice-bowl")
    result = env.service().approve(row.id)
    assert result is not None
    assert result.outcome.value == "readback_failed"
    assert result.status_text is None
    assert result.message == READBACK.format(error="Mealie returned an error (500)")
    (stored,) = env.rows()
    assert (stored.status, stored.imported_slug) == ("pending", "chicken-rice-bowl")
    assert stored.readback_error == "Mealie returned an error (500)"
    assert stored.mealie_recipe_id is None
    assert _slot(env, target).kind == "empty"
    assert len(_creates(env)) == 1


def test_repeated_failed_read_back_never_imports_again(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    _read_back_failed(env, row)
    _read_back_failed(env, row, status=401)
    assert len(_creates(env)) == 1
    assert env.rows()[0].readback_error == "Mealie rejected the API key (401)"
    env.mealie.allow_detail_on("chicken-rice-bowl")
    result = env.service().approve(row.id)
    assert result is not None
    assert result.outcome.value == "imported"
    assert result.status_text == result.message
    (stored,) = env.rows()
    assert (stored.status, stored.mealie_recipe_id) == ("approved", _imported(env).id)
    assert stored.readback_error is None
    assert _slot(env, target).mealie_recipe_id == _imported(env).id
    assert len(_creates(env)) == 1


def test_second_approve_after_a_changed_slot_reports_it(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    _read_back_failed(env, row)
    env.session.execute(
        update(PlanSlot)
        .where(PlanSlot.id == target)
        .values(kind="recipe", mealie_recipe_id="other", recipe_name="Other")
    )
    env.session.commit()
    env.mealie.allow_detail_on("chicken-rice-bowl")
    result = env.service().approve(row.id)
    assert result is not None
    assert "has changed" in result.message
    assert env.rows()[0].status == "approved"
    assert _slot(env, target).mealie_recipe_id == "other"
    assert len(_creates(env)) == 1


def test_deny_after_a_failed_read_back_is_refused(env: Env) -> None:
    _, row = _proposed(env)
    _read_back_failed(env, row)
    before = len(env.mealie.requests)
    result = env.service().deny(row.id)
    assert result is not None
    assert (result.outcome.value, result.message) == (
        "unchanged",
        "Already imported, so it can't be denied",
    )
    (stored,) = env.rows()
    assert stored.status == "pending"
    assert stored.readback_error == "Mealie returned an error (500)"
    assert not DeniedUrlRepository(env.session).is_denied(URL)
    assert len(env.mealie.requests) == before


def test_failed_history_read_still_counts_as_imported(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    broken = HistoryFails(env.mealie.base_url, env.mealie.api_key, env.mealie.transport)
    result = env.service(broken).approve(row.id)
    assert result is not None
    assert result.outcome.value == "imported"
    assert result.message == (
        "Imported Chicken rice bowl, but it could not be placed: Mealie rejected the API key (401)"
    )
    assert env.rows()[0].status == "approved"
    assert _slot(env, target).kind == "empty"


def test_deny_remembers_the_url_and_changes_nothing_else(env: Env) -> None:
    _, row = _proposed(env)
    target = row.target_slot_id
    before = len(env.mealie.requests)
    result = env.service().deny(row.id)
    assert result is not None
    assert result.message == "Denied Chicken rice bowl. It will not be suggested again"
    assert env.rows()[0].status == "denied"
    assert DeniedUrlRepository(env.session).is_denied(URL)
    assert env.mealie.writes == []
    assert len(env.mealie.requests) == before
    assert _slot(env, target).kind == "empty"


def test_deny_after_approve_changes_nothing(env: Env) -> None:
    _, row = _proposed(env)
    service = env.service()
    service.approve(row.id)
    result = service.deny(row.id)
    assert result is not None
    assert result.message == "Already imported, so it can't be denied"
    assert env.rows()[0].status == "approved"
    assert not DeniedUrlRepository(env.session).is_denied(URL)


def test_deny_twice_is_harmless_and_approve_after_deny_imports_nothing(env: Env) -> None:
    _, row = _proposed(env)
    service = env.service()
    service.deny(row.id)
    again = service.deny(row.id)
    assert again is not None
    assert (again.outcome.value, again.message) == ("unchanged", "Already denied")
    approve = service.approve(row.id)
    assert approve is not None
    assert approve.message == "Already denied"
    assert _creates(env) == []


SITE_A = "https://x.com/one"
SITE_SUB = "https://m.x.com/two"
SITE_OTHER = "https://notx.com/three"


def _queue(env: Env, *urls: str, days: int = 3) -> tuple[int, dict[str, Suggestion]]:
    """A plan with one pending suggestion per URL; the new rows by URL."""
    titles = {url: f"Dish {number}" for number, url in enumerate(urls)}
    for url, title in titles.items():
        add_page(env.mealie, url, title, ["chicken", "rice"])
    env.finder.urls = list(urls)
    env.count(len(urls))
    plan_id = env.plan(days)
    env.service().discover(plan_id)
    rows = {row.url: row for row in env.rows() if row.plan_id == plan_id}
    assert set(rows) == set(urls)
    return plan_id, rows


def _statuses(env: Env) -> dict[str, str]:
    return {row.url: row.status for row in env.rows()}


def _rules(env: Env) -> dict[str, str]:
    return {entry.domain: entry.rule.value for entry in env.sites.list()}


def test_blocking_a_site_denies_its_subdomains_and_nothing_else(env: Env) -> None:
    _chicken(env)
    _, rows = _queue(env, SITE_A, SITE_SUB, SITE_OTHER)
    result = env.service().deny(rows[SITE_A].id, block_site=True)
    assert result is not None
    assert (result.outcome.value, result.message) == ("denied", "Denied Dish 0 and blocked x.com")
    assert _statuses(env) == {SITE_A: "denied", SITE_SUB: "denied", SITE_OTHER: "pending"}
    denied = DeniedUrlRepository(env.session)
    assert denied.is_denied(SITE_A)
    assert denied.is_denied(SITE_SUB)
    assert not denied.is_denied(SITE_OTHER)
    assert _rules(env) == {"x.com": "deny"}
    assert env.mealie.writes == []


def test_blocking_leaves_unread_imports_and_other_plans_pending(env: Env) -> None:
    _chicken(env)
    other_plan_url = "https://x.com/other-plan"
    _queue(env, other_plan_url)
    unread = "https://x.com/unread"
    _, rows = _queue(env, SITE_A, unread)
    env.session.execute(
        update(Suggestion).where(Suggestion.id == rows[unread].id).values(imported_slug="slug")
    )
    env.session.commit()
    env.session.expire_all()
    env.service().deny(rows[SITE_A].id, block_site=True)
    assert _statuses(env) == {other_plan_url: "pending", unread: "pending", SITE_A: "denied"}
    denied = DeniedUrlRepository(env.session)
    assert not denied.is_denied(unread)
    assert not denied.is_denied(other_plan_url)


def test_blocking_keeps_a_narrower_entry(env: Env) -> None:
    _chicken(env)
    _, rows = _queue(env, SITE_A)
    env.sites.add("m.x.com", "allow")
    env.service().deny(rows[SITE_A].id, block_site=True)
    assert _rules(env) == {"m.x.com": "allow", "x.com": "deny"}


def test_ticked_approve_with_a_failed_read_back_still_allows_the_site(env: Env) -> None:
    _, row = _proposed(env)
    env.mealie.fail_detail_on("chicken-rice-bowl")
    result = env.service().approve(row.id, allow_site=True)
    assert result is not None
    assert result.outcome.value == "readback_failed"
    assert _rules(env) == {"bbcgoodfood.com": "allow"}


@pytest.mark.parametrize(
    ("first", "message"), [("approve", "Already imported"), ("deny", "Already denied")]
)
def test_ticked_approve_of_a_decided_suggestion_changes_no_list(
    env: Env, first: str, message: str
) -> None:
    _, row = _proposed(env)
    service = env.service()
    getattr(service, first)(row.id)
    result = service.approve(row.id, allow_site=True)
    assert result is not None
    assert (result.outcome.value, result.message) == ("unchanged", message)
    assert _rules(env) == {}


@pytest.mark.parametrize(
    ("state", "message"),
    [
        ("approved", "Already imported, so it can't be denied"),
        ("denied", "Already denied"),
        ("unread", "Already imported, so it can't be denied"),
    ],
)
def test_ticked_deny_that_is_refused_changes_nothing(env: Env, state: str, message: str) -> None:
    _chicken(env)
    _, rows = _queue(env, SITE_A, SITE_SUB)
    first = rows[SITE_A]
    service = env.service()
    if state == "approved":
        service.approve(first.id)
    elif state == "denied":
        service.deny(first.id)
    else:
        env.mealie.fail_detail_on("dish-0")
        service.approve(first.id)
    before = _statuses(env)
    result = service.deny(first.id, block_site=True)
    assert result is not None
    assert (result.outcome.value, result.message) == ("unchanged", message)
    assert _rules(env) == {}
    assert _statuses(env) == before
    assert before[SITE_SUB] == "pending"


def test_denied_url_is_never_stored_again_until_cleared(env: Env) -> None:
    plan_id, row = _proposed(env)
    env.service().deny(row.id)
    env.finder.urls = [URL]
    assert env.service().discover(plan_id).stored == 0
    assert env.service().discover(env.plan(days=2)).stored == 0
    assert [r.status for r in env.rows()] == ["denied"]
    assert DeniedUrlsService(env.session).count() == 1
    assert DeniedUrlsService(env.session).clear() == 1
    assert DeniedUrlsService(env.session).count() == 0
    assert env.service().discover(env.plan(days=2)).stored == 1


def test_rerun_skips_stored_urls_and_pending_targets(env: Env) -> None:
    plan_id, _ = _proposed(env, days=2)
    add_page(env.mealie, URL2, "Chicken peppers", ["chicken", "peppers"])
    env.finder.urls = [URL, URL2]
    result = env.service().discover(plan_id)
    assert result.asked > 0
    assert result.stored == 1
    rows = env.rows()
    assert len(rows) == 2
    targets = [r.target_slot_id for r in rows if r.target_slot_id is not None]
    assert len(targets) == len(set(targets))
    again = env.service().discover(plan_id)
    assert (again.stored, again.status) == (0, None)
    assert again.asked > 0


# -- the suggestion target (F34) -----------------------------------------------------------------

ABOUT = "https://example.com/about"


class DownAfterOne(FakeUrlFinder):
    """The first search works; every later one fails."""

    def find_recipe_urls(
        self,
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        found = super().find_recipe_urls(ingredients, count, exclude_domains, exclude_urls)
        if len(self.calls) > 1:
            raise LlmUnavailableError("Anthropic")
        return found


def _pages(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"])


def test_follow_ups_ask_for_the_shortfall_and_stop_at_the_target(env: Env) -> None:
    _pages(env)
    env.finder.replies = [[URL], [URL2, URL3], [ABOUT]]
    result = env.service().discover(env.plan(), max_requests=3)
    assert (result.asked, result.stored, result.status) == (3, 3, None)
    assert [call.count for call in env.finder.calls] == [3, 2]


def test_every_survivor_is_stored_even_past_the_target(env: Env) -> None:
    _pages(env)
    env.count(1)
    env.finder.urls = [URL, URL2, URL3]
    result = env.service().discover(env.plan(), max_requests=3)
    assert (result.asked, result.stored, result.status) == (1, 3, None)
    assert len(env.finder.calls) == 1


def test_later_searches_exclude_every_url_seen_and_never_scrape_one_twice(env: Env) -> None:
    _pages(env)
    env.sites.add("seriouseats.com", "deny")
    env.sites.add("bbcgoodfood.com", "allow")
    env.mealie.fail_import_on(URL)
    env.finder.replies = [[URL3, URL2, ABOUT, URL], [URL3 + "/", ABOUT, URL]]
    result = env.service().discover(env.plan(), max_requests=3)
    assert env.finder.calls[0].excluded_urls == ()
    assert env.finder.calls[1].excluded_urls == tuple(sorted([URL, URL2, URL3, ABOUT]))
    assert len(env.scrapes()) == 3  # the denied site is never fetched
    assert (result.stored, result.status) == (1, "Found 1 of 3 web recipes")
    assert len(env.finder.calls) == 3  # empty replies count


def test_a_single_search_sends_the_stored_urls_and_reports_no_shortfall(env: Env) -> None:
    _pages(env)
    env.finder.urls = [URL]
    plan_id = env.plan()
    first = env.service().discover(plan_id)
    assert (first.stored, first.status) == (1, None)
    env.service().discover(plan_id)
    assert env.finder.calls[1].excluded_urls == (URL,)


def test_auto_imports_count_towards_the_number_found(env: Env) -> None:
    _pages(env)
    env.count(2)
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.replies = [[URL]]
    result = env.service().discover(env.plan(2), max_requests=3)
    assert env.rows()[0].status == "auto_imported"
    assert (result.stored, result.status) == (1, "Found 1 of 3 web recipes")


def test_auto_import_notes_come_before_the_shortfall(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Tofu", ["tofu"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.replies = [[URL]]
    result = env.service().discover(env.plan(), max_requests=3)
    assert result.status == (
        "Imported Tofu. Pick it from a slot's options. Found 1 of 3 web recipes"
    )


def test_a_failing_follow_up_keeps_rows_and_shows_only_the_error(
    env: Env, caplog: pytest.LogCaptureFixture
) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Tofu", ["tofu"])
    env.sites.add("bbcgoodfood.com", "allow")  # leaves a note that must not be shown
    env.finder = DownAfterOne(urls=[URL])
    with caplog.at_level("WARNING"):
        result = env.service().discover(env.plan(), max_requests=3)
    assert (result.asked, result.stored, result.status) == (3, 1, "Anthropic is unavailable")
    assert len(env.rows()) == 1
    assert len(env.finder.calls) == 2
    (record,) = [r for r in caplog.records if r.name.endswith("services.suggestion")]
    text = record.getMessage()
    for expected in ("anthropic", "m1", "web_search", "LlmUnavailableError"):
        assert expected in text
    assert "sk-test" not in text
    assert "is unavailable" not in text
    assert record.exc_info is None


def test_a_mealie_error_ends_the_searches_with_only_its_message(env: Env) -> None:
    _pages(env)
    env.finder.urls = [URL, URL2]
    flaky = Flaky(env.mealie.base_url, env.mealie.api_key, env.mealie.transport)
    result = env.service(flaky).discover(env.plan(), max_requests=3)
    assert (result.stored, result.status) == (1, "Mealie rejected the API key (401)")
    assert len(env.finder.calls) == 1


# -- slots after an auto-import (ADR-019) --------------------------------------------------------


def _slot_ids(env: Env) -> list[int]:
    """Slot ids in date order."""
    return [row.id for row in env.session.scalars(select(PlanSlot).order_by(PlanSlot.date))]


def test_second_auto_import_targets_the_slot_leftovers_did_not_take(env: Env) -> None:
    add_page(env.mealie, URL, "One", ["beef", "carrot"], servings=4)
    add_page(env.mealie, URL2, "Two", ["lentils", "onion"], servings=4)
    env.sites.add("bbcgoodfood.com", "allow")
    env.sites.add("seriouseats.com", "allow")
    env.finder.urls = [URL, URL2]
    plan_id = env.plan(3, LeftoverMode.SAME_MEAL)
    assert env.service().discover(plan_id).status is None
    second = env.rows()[1]
    assert (second.placement, second.target_slot_id) == ("fill", _slot_ids(env)[2])


def test_pending_slots_and_the_imported_slot_stay_taken_after_a_reload(env: Env) -> None:
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.urls = [URL2, URL, URL3]
    assert env.service().discover(env.plan(3)).stored == 3
    assert [row.target_slot_id for row in env.rows()] == _slot_ids(env)


def test_no_fill_target_on_a_slot_that_became_a_leftover(env: Env) -> None:
    add_page(env.mealie, URL, "One", ["chicken", "rice"], servings=4)
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"], servings=4)
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"], servings=4)
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.urls = [URL2, URL, URL3]
    assert env.service().discover(env.plan(3, LeftoverMode.SAME_MEAL)).stored == 3
    first, imported, third = env.rows()
    days = _slot_ids(env)
    assert (first.target_slot_id, imported.target_slot_id) == (days[0], days[1])
    assert _slot(env, days[2]).kind == "leftover"
    assert (third.placement, third.target_slot_id) == ("none", None)


def test_reload_keeps_virtual_placements_except_over_leftovers() -> None:
    first, second, third = ((dt.date(2026, 12, day), "dinner") for day in (1, 2, 3))

    def state(key: tuple[dt.date, str], kind: SlotKind) -> SlotState:
        return SlotState(key[0], key[1], kind, None, None)

    run = _Run(
        plan_id=1,
        states={key: state(key, SlotKind.EMPTY) for key in (first, second, third)},
        slot_ids={},
        resolved={},
        plan_keys=frozenset(),
        labels={},
        staple_keys=frozenset(),
        no_repeat_days=14,
        library_urls=frozenset(),
        seen=set(),
    )
    run.extend({"rice": 1}, "A", first)
    run.stored = 1
    run.extend({"egg": 1}, "B", second)
    fresh = {
        first: state(first, SlotKind.LEFTOVER),
        second: state(second, SlotKind.EMPTY),
        third: state(third, SlotKind.EMPTY),
    }
    run.reload(fresh, third, "real", {"beef": 1})
    assert run.states[first].kind is SlotKind.LEFTOVER
    assert (run.states[second].kind, run.states[second].recipe_id) == (SlotKind.RECIPE, "web:1")
    assert run.claimed == {first, second, third}
    assert run.resolved["real"] == {"beef": 1}


def test_no_write_transaction_is_open_during_network_calls(cenv: ClassifiedEnv) -> None:
    database = cenv.session.get_bind().engine.url.database
    assert database is not None
    checked: list[str] = []

    def unlocked(step: str) -> None:
        other = sqlite3.connect(database, timeout=0, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")  # raises "database is locked" if a write is open
            other.execute("ROLLBACK")
        finally:
            other.close()
        checked.append(step)

    class Finder(FakeUrlFinder):
        def find_recipe_urls(
            self,
            ingredients: Sequence[str],
            count: int,
            exclude_domains: Sequence[str],
            exclude_urls: Sequence[str] = (),
        ) -> list[str]:
            unlocked("search")
            return super().find_recipe_urls(ingredients, count, exclude_domains, exclude_urls)

    class Classifier(FakeClassifier):
        def classify_recipes(self, recipes: Sequence[RecipeToClassify]) -> dict[str, RecipeLabels]:
            unlocked("classify")
            return super().classify_recipes(recipes)

        def classify_dish_names(self, items: Sequence[tuple[str, str]]) -> dict[str, str]:
            unlocked("dishes")
            return super().classify_dish_names(items)

    class Client(MealieClient):
        def test_scrape(self, url: str) -> ScrapePreview:
            unlocked("scrape")
            return super().test_scrape(url)

        def create_from_url(self, url: str) -> str:
            unlocked("create")
            return super().create_from_url(url)

        def parse_ingredients(self, lines: Sequence[str]) -> tuple[ParsedIngredient, ...]:
            unlocked("parse")
            return super().parse_ingredients(lines)

        def list_foods(self) -> tuple[NamedRef, ...]:
            unlocked("foods")
            return super().list_foods()

        def create_food(self, name: str) -> NamedRef:
            unlocked("food")
            return super().create_food(name)

        def save_parsed_ingredients(self, slug: str, updates: Sequence[IngredientUpdate]) -> None:
            unlocked("save")
            super().save_parsed_ingredients(slug, updates)

    cenv.mealie.parse_as("rice", quantity=1, unit=None, food="rice", note="")
    _pages(cenv)
    cenv.attach(Classifier())
    cenv.finder = Finder(replies=[[URL, URL2, URL3]])
    cenv.sites.add("bbcgoodfood.com", "allow")
    cenv.sites.add("seriouseats.com", "allow")
    cenv.mealie.fail_import_on(URL2)
    client = Client(cenv.mealie.base_url, cenv.mealie.api_key, cenv.mealie.transport)
    result = cenv.service(client).discover(cenv.plan(), max_requests=3)
    assert result.stored == 2
    assert {"search", "classify", "dishes", "scrape", "create"} <= set(checked)
    assert {"parse", "foods", "food", "save"} <= set(checked)
    assert (checked.count("scrape"), checked.count("create")) == (3, 2)


def _dish_requests(env: ClassifiedEnv) -> list[tuple[str, ...]]:
    return [r.items for r in env.classifier.requests if r.kind == "dishes"]


def _flags(env: Env, plan_id: int) -> tuple[bool, bool]:
    env.session.expire_all()
    plan = env.session.get(Plan, plan_id)
    assert plan is not None
    return plan.classification_failed, plan.ingredients_failed


def _name_library(env: ClassifiedEnv) -> None:
    ClassificationService(env.session, env.providers, env.clock).classify()


def test_a_page_for_a_library_dish_is_dropped_and_still_counts_as_seen(
    cenv: ClassifiedEnv,
) -> None:
    _pages(cenv)
    cenv.classifier.dish_name("One", "chicken stir-fry")
    cenv.finder.replies = [[URL], [URL2]]
    plan_id = cenv.plan()
    _name_library(cenv)
    before = len(cenv.classifier.requests)
    result = cenv.service().discover(plan_id, max_requests=2)
    assert [row.url for row in cenv.rows()] == [URL2]
    assert [call.count for call in cenv.finder.calls] == [3, 3]
    assert cenv.finder.calls[1].excluded_urls == (URL,)
    assert result.stored == 1
    kinds = {r.kind for r in cenv.classifier.requests[before:]}
    assert kinds == {"recipes", "dishes"}  # Find more asks for no library classification
    assert _dish_requests(cenv) == [("Chicken stir-fry",), ("One",), ("Two",)]
    assert _flags(cenv, plan_id) == (False, False)


@pytest.mark.parametrize("readback_fails", [False, True])
def test_an_imported_page_counts_as_a_library_dish_for_the_rest_of_the_run(
    cenv: ClassifiedEnv, readback_fails: bool
) -> None:
    _pages(cenv)
    cenv.sites.add("bbcgoodfood.com", "allow")
    cenv.sites.add("seriouseats.com", "allow")
    cenv.classifier.dish_name("One", "tray bake")
    cenv.classifier.dish_name("Two", "tray bake")
    if readback_fails:
        cenv.mealie.fail_detail_on("one")
    cenv.finder.urls = [URL, URL2]
    cenv.service().discover(cenv.plan(2))
    assert [row.url for row in cenv.rows()] == [URL]
    assert _dish_requests(cenv) == [("One",), ("Two",)]


def test_every_search_carries_the_sorted_unique_library_dish_names(cenv: ClassifiedEnv) -> None:
    _pages(cenv)
    cenv.classifier.dish_name("Two", "chicken stir-fry")
    cenv.finder.replies = [[URL], [URL2]]
    plan_id = cenv.plan()
    _name_library(cenv)
    cenv.service().discover(plan_id, max_requests=2)
    names = [call.dish_names for call in cenv.finder.calls]
    assert len(names) == 2
    assert names[0] == names[1]
    assert names[0] == tuple(sorted(set(names[0])))
    assert "chicken stir-fry" in names[0]


def test_a_dish_imported_in_the_run_is_avoided_by_the_next_search(cenv: ClassifiedEnv) -> None:
    _pages(cenv)
    cenv.sites.add("bbcgoodfood.com", "allow")
    cenv.classifier.dish_name("One", "tray bake")
    cenv.finder.replies = [[URL], [URL2]]
    cenv.service().discover(cenv.plan(), max_requests=2)
    assert "tray bake" not in cenv.finder.calls[0].dish_names
    assert "tray bake" in cenv.finder.calls[1].dish_names


def test_a_title_the_reply_leaves_out_is_checked_by_url_only_with_no_flag(
    cenv: ClassifiedEnv,
) -> None:
    _pages(cenv)
    cenv.classifier.dish_name("One", "x" * 81)
    cenv.finder.urls = [URL]
    plan_id = cenv.plan()
    assert cenv.service().discover(plan_id).stored == 1
    assert _flags(cenv, plan_id) == (False, False)


def test_a_failed_dish_request_flags_only_the_classification_and_is_logged(
    cenv: ClassifiedEnv, caplog: pytest.LogCaptureFixture
) -> None:
    _pages(cenv)
    cenv.classifier.fail_dishes = True
    cenv.finder.urls = [URL, URL2]
    plan_id = cenv.plan()
    cenv.session.execute(update(Plan).values(ingredients_failed=True))
    cenv.session.commit()
    with caplog.at_level("WARNING"):
        result = cenv.service().discover(plan_id)
    assert result.stored == 2
    assert _flags(cenv, plan_id) == (True, True)
    expected = "Classification failed: provider=anthropic model=m1 step=dishes error="
    logged = [r.getMessage() for r in caplog.records if "step=dishes" in r.getMessage()]
    assert logged == [expected + "LlmUnavailableError"] * 2
    assert "sk-test" not in caplog.text


def test_reply_text_is_never_stored_or_sent_to_mealie(env: Env) -> None:
    plan_id, row = _proposed(env)
    env.finder.reply_text = "FULLRECIPE: mix 2 cups rice with chicken"
    env.finder.urls = [URL2]
    add_page(env.mealie, URL2, "Chicken peppers", ["chicken", "peppers"])
    env.service().discover(plan_id)
    env.service().approve(row.id)
    for stored in env.rows():
        values = [stored.url, stored.domain, stored.title, stored.status, *stored.ingredients]
        assert not any("FULLRECIPE" in str(value) for value in values)
    assert not any(b"FULLRECIPE" in request.content for request in env.mealie.requests)


# -- preferences and preview levels (PRD 014, ADR-030) -------------------------------------------


def _ticked(env: Env, *preferences: Preference, days: int = 1) -> int:
    """A plan with these preferences ticked."""
    plan_id = env.plan(days)
    env.session.execute(update(Plan).values(preferences=[p.value for p in preferences]))
    env.session.commit()
    return plan_id


def _web_page(env: Env, calories: str | None = None, url: str = URL, name: str = "Web") -> None:
    env.mealie.pages[url] = ScrapeResult(name, ["chicken", "rice"], 4, url, calories=calories)


def test_every_search_carries_the_plans_preferences_and_meals(env: Env) -> None:
    _pages(env)
    env.finder.replies = [[URL], [URL2], [], [URL3]]
    plan_id = _ticked(env, Preference.LOWER_CALORIE, Preference.LOWER_COST)
    env.service().discover(plan_id, max_requests=3)
    env.service().discover(plan_id)  # Find more
    assert len(env.finder.calls) == 4
    for call in env.finder.calls:
        assert call.preferences == (Preference.LOWER_CALORIE, Preference.LOWER_COST)
        assert call.meals == (Meal.DINNER,)


def test_a_poor_match_is_not_stored_and_the_next_search_asks_for_the_shortfall(env: Env) -> None:
    _pages(env)
    _web_page(env, "800")
    env.finder.replies = [[URL, URL2], [URL3]]
    plan_id = _ticked(env, Preference.LOWER_CALORIE)
    env.service().discover(plan_id, max_requests=2)
    assert [row.url for row in env.rows()] == [URL2, URL3]
    first, second = env.finder.calls
    assert URL in second.excluded_urls
    assert second.count == first.count - 1


def test_a_poor_match_on_an_allowed_site_is_not_imported(env: Env) -> None:
    _chicken(env)
    _web_page(env, "800")
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.urls = [URL]
    assert env.service().discover(_ticked(env, Preference.LOWER_CALORIE)).stored == 0
    assert env.rows() == []
    assert _creates(env) == []


@pytest.mark.parametrize(
    ("figure", "ai", "stored"),
    [
        (None, None, {}),
        (None, "medium", {"level": "medium", "source": "ai"}),
        ("500 kcal", None, {"level": "medium", "source": "mealie"}),
        ("300 kcal", "high", {"level": "low", "source": "mealie"}),
    ],
)
def test_unknown_medium_and_mealie_low_previews_are_kept(
    cenv: ClassifiedEnv, figure: str | None, ai: str | None, stored: dict[str, str]
) -> None:
    _chicken(cenv)
    _web_page(cenv, figure)
    cenv.classifier.levels("Web", calorie=ai)
    cenv.finder.urls = [URL]
    plan_id = _ticked(cenv, Preference.LOWER_CALORIE)
    assert cenv.service().discover(plan_id).stored == 1
    (row,) = cenv.rows()
    assert row.levels == ({"calorie": stored} if stored else {})


@pytest.mark.parametrize(("figure", "ai"), [("800 kcal", "low"), (None, "high")])
def test_a_high_figure_or_high_ai_level_alone_drops_the_preview(
    cenv: ClassifiedEnv, figure: str | None, ai: str
) -> None:
    _chicken(cenv)
    _web_page(cenv, figure)
    cenv.classifier.levels("Web", calorie=ai)
    cenv.finder.urls = [URL]
    plan_id = _ticked(cenv, Preference.LOWER_CALORIE)
    assert cenv.service().discover(plan_id).stored == 0
    assert cenv.rows() == []


def test_a_failed_classification_leaves_only_the_mealie_figures(cenv: ClassifiedEnv) -> None:
    _chicken(cenv)
    _web_page(cenv)
    _web_page(cenv, "800 kcal", URL2, "Rich")
    cenv.classifier.levels("Web", calorie="high")
    cenv.classifier.fail = True
    cenv.finder.urls = [URL, URL2]
    cenv.service().discover(_ticked(cenv, Preference.LOWER_CALORIE))
    assert [(row.url, row.levels) for row in cenv.rows()] == [(URL, {})]


def test_nothing_is_dropped_without_a_preference_and_every_known_level_is_stored(
    cenv: ClassifiedEnv,
) -> None:
    _chicken(cenv)
    _web_page(cenv, "800 kcal")
    cenv.classifier.levels("Web", protein="low", cost="high")
    cenv.finder.urls = [URL]
    assert cenv.service().discover(cenv.plan()).stored == 1
    (row,) = cenv.rows()
    assert row.levels == {
        "calorie": {"level": "high", "source": "mealie"},
        "protein": {"level": "low", "source": "ai"},
        "cost": {"level": "high", "source": "ai"},
    }
    assert len(_suggestion_requests(cenv)) == 1  # the levels need no extra request


# -- levels on placement and import (F76, F79) ---------------------------------------------------


def test_a_library_recipes_ai_level_counts_when_placing(cenv: ClassifiedEnv) -> None:
    cenv.mealie.add_recipe("Chicken", ["chicken", "rice"])
    _web_page(cenv)
    cenv.classifier.levels("Chicken", calorie="low")
    cenv.classifier.levels("Web", calorie="medium")
    cenv.finder.urls = [URL]
    plan_id = _ticked(cenv, Preference.LOWER_CALORIE)
    _name_library(cenv)
    assert cenv.service().discover(plan_id).stored == 1
    (row,) = cenv.rows()
    assert row.placement == "none"


def _level_rows(env: Env) -> list[tuple[str, str | None, str | None, str | None, str | None]]:
    env.session.expire_all()
    return [
        (row.mealie_id, row.calorie, row.protein, row.cost, row.source_updated)
        for row in env.session.scalars(select(RecipeAiLevels))
    ]


@pytest.mark.parametrize("auto", [False, True])
def test_an_import_keeps_the_suggestions_ai_levels(cenv: ClassifiedEnv, auto: bool) -> None:
    cenv.mealie.parse_as("rice", quantity=1, unit=None, food="rice", note="")
    _web_page(cenv, "300 kcal")
    cenv.classifier.levels("Web", protein="high", cost="low")
    if auto:
        cenv.sites.add("bbcgoodfood.com", "allow")
    cenv.finder.urls = [URL]
    plan_id = cenv.plan()
    cenv.service().discover(plan_id)
    before = len(_suggestion_requests(cenv))
    if not auto:
        cenv.service().approve(cenv.rows()[0].id)
    recipe = _imported(cenv)
    cached = cenv.session.get(RecipeCache, recipe.id)
    assert cached is not None
    assert cached.date_updated == recipe.date_updated
    assert _level_rows(cenv) == [(recipe.id, None, "high", "low", recipe.date_updated)]
    assert len(_suggestion_requests(cenv)) == before == 1


@pytest.mark.parametrize("figure", [None, "300 kcal"])
def test_an_import_without_ai_levels_stores_none(cenv: ClassifiedEnv, figure: str | None) -> None:
    _web_page(cenv, figure)
    cenv.finder.urls = [URL]
    cenv.service().discover(cenv.plan())
    cenv.service().approve(cenv.rows()[0].id)
    assert cenv.rows()[0].status == "approved"
    assert _level_rows(cenv) == []


def test_a_failed_read_back_stores_no_levels(cenv: ClassifiedEnv) -> None:
    _web_page(cenv)
    cenv.classifier.levels("Web", calorie="low")
    cenv.finder.urls = [URL]
    cenv.service().discover(cenv.plan())
    cenv.mealie.fail_detail_on("web")
    result = cenv.service().approve(cenv.rows()[0].id)
    assert result is not None
    assert result.outcome.value == "readback_failed"
    assert _level_rows(cenv) == []


# -- parsed ingredients (F53, ADR-021) -----------------------------------------------------------

NOT_PARSED = "; its ingredients weren't parsed"


def test_failed_parse_suffixes_an_unplaced_message_and_imports_once(env: Env) -> None:
    _, row = _proposed(env)
    env.session.execute(update(Suggestion).values(target_slot_id=None))
    env.session.commit()
    env.mealie.fail_parser()
    result = env.service().approve(row.id)
    assert result is not None
    assert result.unparsed
    assert result.message == (
        "Imported Chicken rice bowl. Pick it from a slot's options" + NOT_PARSED
    )
    assert env.rows()[0].status == "approved"
    assert "Chicken rice bowl" in _cached_names(env)
    assert len(_creates(env)) == 1


def test_finishing_approve_after_a_failed_read_back_parses(env: Env) -> None:
    env.mealie.parse_as("rice", quantity=1, unit=None, food="rice", note="")
    _, row = _proposed(env)
    _read_back_failed(env, row)
    assert env.mealie.food_names == []
    env.mealie.allow_detail_on("chicken-rice-bowl")
    result = env.service().approve(row.id)
    assert result is not None
    assert not result.unparsed
    assert env.mealie.food_names == ["rice"]
    assert len(_creates(env)) == 1


def test_unplaced_auto_import_with_a_failed_parse_gives_one_note(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Tofu", ["tofu"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.mealie.fail_parser()
    env.finder.urls = [URL]
    result = env.service().discover(env.plan())
    assert result.status == "Imported Tofu. Pick it from a slot's options" + NOT_PARSED


def test_successful_placed_auto_import_gives_no_note(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    env.finder.urls = [URL]
    result = env.service().discover(env.plan(2))
    assert (result.stored, result.status) == (1, None)


def test_the_parsed_recipe_is_cached_as_mealie_lists_it(env: Env) -> None:
    env.mealie.parse_as("rice", quantity=1, unit=None, food="rice", note="")
    _, row = _proposed(env)
    env.service().approve(row.id)
    recipe = _imported(env)
    library = LibraryService(env.session, env.client)
    cached = {r.mealie_id: r.date_updated for r in env.session.scalars(select(RecipeCache))}
    assert cached[recipe.id] == recipe.date_updated
    before = len(env.mealie.requests)
    library.refresh()
    paths = [r.url.path for r in env.mealie.requests[before:]]
    assert f"/api/recipes/{recipe.slug}" not in paths
