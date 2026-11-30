"""Web discovery for a generated plan: drops, placement, outages (F06)."""

import datetime as dt
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmUnavailableError
from mealie_manager.clients.mealie import MealieAuthError, MealieClient
from mealie_manager.clock import FixedClock
from mealie_manager.db.models import AppSettings, PlanSlot, Suggestion
from mealie_manager.db.repositories import DeniedUrlRepository
from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.domain.models import LeftoverMode, Meal, PlanRequest, ScrapePreview
from mealie_manager.services.library import LibraryService
from mealie_manager.services.planning import PlanService
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.site_rules import SiteRulesService
from mealie_manager.services.suggestion import SuggestionService
from tests.acceptance.helpers import add_page
from tests.conftest import TEST_SECRET_KEY
from tests.fakes.fake_llm import FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie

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
        self, ingredients: object, count: int, exclude_domains: object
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

    def _factory(self, provider: str, api_key: str, model: str) -> FakeUrlFinder:
        self.finder.provider, self.finder.api_key, self.finder.model = provider, api_key, model
        return self.finder

    def link(self) -> None:
        self.providers.save("anthropic", "sk-test", "")
        self.providers.set_active("anthropic")

    def service(self, client: MealieClient | None = None) -> SuggestionService:
        client = client or self.client
        return SuggestionService(
            self.session, client, self.providers, LibraryService(self.session, client), self.sites
        )

    def plan(self, days: int = 1) -> int:
        library = LibraryService(self.session, self.client)
        request = PlanRequest(
            dt.date(2026, 12, 1), days, 2, (Meal.DINNER,), LeftoverMode.NONE, seed=1
        )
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


def test_no_shared_key_and_no_empty_slot_is_dropped(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "Tofu", ["tofu"])
    assert _run(env, [URL]) == 0


def test_only_a_shared_staple_does_not_count(env: Env) -> None:
    env.mealie.add_recipe("Chicken", ["chicken", "salt"])
    add_page(env.mealie, URL, "Tofu", ["tofu", "salt"])
    assert _run(env, [URL]) == 0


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
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    add_page(env.mealie, URL2, "Two", ["chicken", "peppers"])
    add_page(env.mealie, URL3, "Three", ["rice", "peppers"])
    assert _run(env, [URL, URL2, URL3]) == 3
    rows = env.rows()
    slot_id = env.session.scalars(select(PlanSlot.id)).one()
    assert [(r.placement, r.target_slot_id) for r in rows] == [
        ("swap", slot_id),
        ("none", None),
        ("none", None),
    ]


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


def test_allow_listed_domain_is_pending_and_nothing_is_written(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.sites.add("bbcgoodfood.com", "allow")
    assert _run(env, [URL]) == 1
    assert env.rows()[0].status == "pending"
    assert env.mealie.writes == []


def test_only_urls_are_kept_from_the_reply(env: Env) -> None:
    _chicken(env)
    add_page(env.mealie, URL, "One", ["chicken", "rice"])
    env.finder.reply_text = "Here is a great recipe SECRETPROSE"
    assert _run(env, [URL]) == 1
    (row,) = env.rows()
    values = [row.url, row.domain, row.title, row.status, row.placement, *row.ingredients]
    assert not any("SECRETPROSE" in str(value) for value in values)
