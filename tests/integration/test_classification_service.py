"""``ClassificationService`` against a real temp SQLite, ``FakeMealie`` and ``FakeClassifier``."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi import FastAPI
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmTruncatedError
from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import FixedClock
from mealie_manager.db.repositories import ClassificationRepository, LlmProviderRepository
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.levels import RecipeLevels, ai_levels
from mealie_manager.domain.models import Meal
from mealie_manager.security import encrypt
from mealie_manager.services.classification import (
    DISH_BATCH_SIZE,
    INGREDIENT_BATCH_SIZE,
    RECIPE_BATCH_SIZE,
    ClassificationResult,
    ClassificationService,
    DishNameResult,
    failure_message,
)
from mealie_manager.services.library import LibraryService
from mealie_manager.services.providers import ProviderService
from tests.fakes.fake_llm import FakeClassifier
from tests.fakes.fake_mealie import FakeMealie

KEY = "sk-test-1234"


class Harness:
    def __init__(self, app: FastAPI, session: Session, fake_mealie: FakeMealie, clock: FixedClock):
        self.session = session
        self.secret = app.state.settings.secret_key
        self.providers = ProviderService(
            session,
            self.secret,
            app.state.finder_factory,
            app.state.classifier_factory,
        )
        client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
        self.library = LibraryService(session, client)
        self.service = ClassificationService(session, self.providers, clock)

    def link(self) -> None:
        assert self.providers.link("anthropic", KEY, "m1").ok

    def run(self) -> ClassificationResult:
        self.library.refresh()
        return self.service.classify()


@pytest.fixture
def harness(app: FastAPI, fake_mealie: FakeMealie, clock: FixedClock) -> Iterator[Harness]:
    with app.state.session_factory() as session:
        yield Harness(app, session, fake_mealie, clock)


def _requests(fake: FakeClassifier, kind: str) -> list[tuple[str, ...]]:
    return [request.items for request in fake.requests if request.kind == kind]


def _table_text(app: FastAPI) -> str:
    with app.state.session_factory() as session:
        names = [
            row[0]
            for row in session.execute(text("select name from sqlite_master where type='table'"))
        ]
        return " ".join(
            str(row)
            for name in names
            for row in session.execute(text(f'select * from "{name}"'))  # noqa: S608
        )


@contextmanager
def _statements(app: FastAPI) -> Iterator[list[str]]:
    seen: list[str] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        seen.append(statement)

    engine = app.state.engine
    event.listen(engine, "before_cursor_execute", record)
    try:
        yield seen
    finally:
        event.remove(engine, "before_cursor_execute", record)


def test_batches_hold_at_most_50_recipes(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(51):
        fake_mealie.add_recipe(f"Recipe {index:02d}", [f"item {index:02d}"])
    harness.link()
    harness.run()
    recipes = _requests(fake_classifier, "recipes")
    assert [len(items) for items in recipes] == [RECIPE_BATCH_SIZE, 1]
    assert recipes[0][0] == "Recipe 00"
    assert recipes[1] == ("Recipe 50",)
    keys = _requests(fake_classifier, "ingredients")
    assert [len(items) for items in keys] == [51]


def test_81_keys_give_two_ingredient_requests(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    assert INGREDIENT_BATCH_SIZE == 80
    fake_mealie.add_recipe("Big", [f"ingredient {index:03d}" for index in range(81)])
    harness.link()
    harness.run()
    keys = _requests(fake_classifier, "ingredients")
    assert [len(items) for items in keys] == [INGREDIENT_BATCH_SIZE, 1]
    assert keys[0][0] == "ingredient 000"
    assert keys[1] == ("ingredient 080",)


def test_nothing_pending_makes_no_request(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek", "stock"])
    harness.link()
    harness.run()
    made = len(fake_classifier.requests)
    assert made == 3  # recipes, ingredients, dish names
    harness.run()
    assert len(fake_classifier.requests) == made


def test_a_new_recipe_sends_only_its_name_and_new_keys(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek", "stock"])
    harness.link()
    harness.run()
    fake_mealie.add_recipe("Stew", ["stock", "beef"])
    harness.run()
    assert _requests(fake_classifier, "recipes")[1:] == [("Stew",)]
    assert _requests(fake_classifier, "ingredients")[1:] == [("beef",)]


def test_an_edited_recipe_is_requested_again_alone(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    harness.link()
    harness.run()
    fake_mealie.update_recipe(soup, servings=6)
    harness.run()
    assert _requests(fake_classifier, "recipes")[1:] == [("Soup",)]


def test_result_has_labels_for_fresh_recipes_and_all_ingredients(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    brownies = fake_mealie.add_recipe("Brownies", ["chocolate"])
    fake_classifier.meal_fit("Brownies")
    fake_classifier.meal_fit("Soup", "lunch", "dinner")
    fake_classifier.label("leek", "leek", True)
    harness.link()
    result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed) == (False, False)
    assert result.meal_fit == {
        soup.id: frozenset({Meal.LUNCH, Meal.DINNER}),
        brownies.id: frozenset(),
    }
    assert result.ingredients["leek"] == IngredientLabel("leek", True)


def test_a_stale_recipe_is_left_out_until_it_is_classified_again(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    harness.link()
    harness.run()
    fake_mealie.update_recipe(soup, servings=6)
    harness.library.refresh()
    fake_classifier.fail = True
    stale = harness.service.classify()
    assert (stale.recipes_failed, stale.ingredients_failed) == (True, False)
    assert soup.id not in stale.meal_fit
    fake_classifier.fail = False
    assert soup.id in harness.service.classify().meal_fit


def test_a_classifier_error_stops_the_run_and_stores_nothing_for_the_batch(
    app: FastAPI, harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.fail = True
    harness.link()
    result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed) == (True, False)
    assert result.meal_fit == {}
    assert result.ingredients == {}
    assert len(fake_classifier.requests) == 1
    repo = ClassificationRepository(harness.session)
    assert repo.recipe_rows() == {}
    assert repo.ingredient_rows() == {}


def test_a_later_batch_failure_keeps_the_earlier_batches(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(51):
        fake_mealie.add_recipe(f"Recipe {index:02d}", ["rice"])
    harness.link()
    original = fake_classifier.classify_recipes
    calls: list[int] = []

    def flaky(recipes):
        calls.append(len(recipes))
        if len(calls) == 2:
            fake_classifier.fail = True
        return original(recipes)

    fake_classifier.classify_recipes = flaky  # type: ignore[method-assign]
    result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed) == (True, False)
    assert _requests(fake_classifier, "ingredients") == []
    assert len(result.meal_fit) == RECIPE_BATCH_SIZE
    assert len(ClassificationRepository(harness.session).recipe_rows()) == RECIPE_BATCH_SIZE


def test_a_provider_with_no_model_makes_no_calls_and_reads_no_cache(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    LlmProviderRepository(harness.session).upsert("anthropic", encrypt(harness.secret, KEY), None)
    harness.session.commit()
    result = harness.run()
    assert result == ClassificationResult()
    assert harness.service.labels() == ClassificationResult()
    assert harness.service.classify_suggestion("Soup", ["leek"]).meals is None
    assert fake_classifier.requests == []


def test_an_unreadable_stored_key_fails_without_raising(
    harness: Harness,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    LlmProviderRepository(harness.session).upsert("anthropic", "not-a-valid-secret", "m1")
    harness.session.commit()
    with caplog.at_level(logging.WARNING):
        result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed) == (True, False)
    assert fake_classifier.requests == []
    assert _warnings(caplog) == [_warning("recipes", "NoClassifier")]


def test_a_hostile_reply_stores_labels_only(
    app: FastAPI, harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek", "stock"])
    fake_mealie.add_recipe("Stew", ["beef"])
    fake_classifier.hostile = True
    harness.link()
    result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed) == (False, False)
    stored = _table_text(app)
    assert fake_classifier.hostile_text not in stored
    assert "not-requested" not in stored
    repo = ClassificationRepository(harness.session)
    assert len(repo.recipe_rows()) == 2
    assert set(repo.ingredient_rows()) == {"leek", "stock", "beef"}


def test_without_a_provider_nothing_is_requested_or_read(
    app: FastAPI, harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    with _statements(app) as statements:
        result = harness.run()
    assert fake_classifier.requests == []
    assert result.meal_fit == {}
    assert (result.recipes_failed, result.ingredients_failed) == (False, False)
    touching = [
        sql
        for sql in statements
        if "classifications" in sql and not sql.lstrip().upper().startswith("DELETE")
    ]
    assert touching == []


def test_removing_the_provider_keeps_rows_but_ignores_them_and_relinking_reuses_them(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    harness.link()
    harness.run()
    made = len(fake_classifier.requests)
    before = ClassificationRepository(harness.session).recipe_rows()
    harness.providers.delete("anthropic")
    unlinked = harness.run()
    assert unlinked.meal_fit == {}
    assert unlinked.ingredients == {}
    assert ClassificationRepository(harness.session).recipe_rows() == before
    harness.link()
    relinked = harness.run()
    assert len(fake_classifier.requests) == made
    assert relinked.meal_fit != {}


def test_classification_uses_the_chosen_model(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    harness.link()
    harness.run()
    assert {request.model for request in fake_classifier.requests} == {"m1"}
    assert {request.provider for request in fake_classifier.requests} == {"anthropic"}


def test_classify_suggestion_without_a_provider_makes_no_request(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    result = harness.service.classify_suggestion("Soup", ["leek"])
    assert (result.meals, dict(result.ingredients)) == (None, {})
    assert fake_classifier.requests == []


def test_classify_suggestion_returns_meals_and_stores_only_ingredient_labels(
    app: FastAPI, harness: Harness, fake_classifier: FakeClassifier
) -> None:
    harness.link()
    fake_classifier.meal_fit("Pancakes", "breakfast")
    fake_classifier.label("milk", "milk", True)
    fake_classifier.hostile = True
    result = harness.service.classify_suggestion("Pancakes", ["milk", "flour"])
    assert result.meals == frozenset({Meal.BREAKFAST})
    assert result.ingredients["milk"] == IngredientLabel("milk", True)
    assert set(result.ingredients) == {"milk", "flour"}
    assert [r.kind for r in fake_classifier.requests] == ["recipes", "ingredients"]
    stored = _table_text(app)
    assert "Pancakes" not in stored
    assert fake_classifier.hostile_text not in stored


def test_classify_suggestion_does_not_request_labelled_keys_again(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    harness.link()
    harness.service.classify_suggestion("Soup", ["leek"])
    harness.service.classify_suggestion("Stew", ["leek", "beef"])
    assert _requests(fake_classifier, "ingredients") == [("leek",), ("beef",)]


def test_classify_suggestion_failure_never_raises(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    harness.link()
    harness.service.classify_suggestion("Soup", ["leek"])
    fake_classifier.fail = True
    result = harness.service.classify_suggestion("Stew", ["leek", "beef"])
    assert result.meals is None
    assert set(result.ingredients) == {"leek"}


def _delete_level_rows(harness: Harness) -> None:
    harness.session.execute(text("delete from recipe_ai_levels"))
    harness.session.commit()


def test_a_recipe_without_a_levels_row_is_sent_once_more(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.levels("Soup", cost="low")
    harness.link()
    harness.run()
    _delete_level_rows(harness)
    result = harness.run()
    harness.run()
    assert _requests(fake_classifier, "recipes") == [("Soup",), ("Soup",)]
    assert result.levels == {soup.id: ai_levels(None, None, "low")}


def test_a_row_with_no_levels_counts_as_done(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    harness.link()
    harness.run()
    result = harness.run()
    assert _requests(fake_classifier, "recipes") == [("Soup",)]
    assert result.levels == {soup.id: RecipeLevels()}


def test_a_failed_levels_run_keeps_the_stored_meal_fit_and_writes_nothing(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.meal_fit("Soup", "lunch")
    harness.link()
    harness.run()
    _delete_level_rows(harness)
    fake_classifier.fail = True
    result = harness.run()
    assert result.recipes_failed is True
    assert result.meal_fit == {soup.id: frozenset({Meal.LUNCH})}
    assert result.levels == {}
    assert ClassificationRepository(harness.session).level_rows() == {}


def test_a_cut_off_recipe_batch_stores_both_kinds_of_row(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(5):
        fake_mealie.add_recipe(f"Recipe {index}", ["rice"])
    _cut_off_recipes_above(fake_classifier, 2)
    harness.link()
    harness.run()
    repo = ClassificationRepository(harness.session)
    assert len(repo.recipe_rows()) == 5
    assert set(repo.level_rows()) == set(repo.recipe_rows())


def test_levels_of_removed_recipes_are_purged(harness: Harness, fake_mealie: FakeMealie) -> None:
    soup = fake_mealie.add_recipe("Leek Soup", ["leek"])
    stew = fake_mealie.add_recipe("Beef Stew", ["beef"])
    harness.link()
    harness.run()
    fake_mealie.delete_recipe(soup)
    result = harness.run()
    assert set(ClassificationRepository(harness.session).level_rows()) == {stew.id}
    assert set(result.levels) == {stew.id}


def test_without_a_model_stored_levels_are_not_returned(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.levels("Soup", cost="low")
    harness.link()
    harness.run()
    LlmProviderRepository(harness.session).upsert("anthropic", encrypt(harness.secret, KEY), None)
    harness.session.commit()
    assert harness.run().levels == {}
    assert harness.service.labels().levels == {}


def _warnings(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name == "mealie_manager.services.classification"
        and record.levelno == logging.WARNING
        and record.exc_info is None
    ]


def _warning(step: str, error: str) -> str:
    return f"Classification failed: provider=anthropic model=m1 step={step} error={error}"


def _cut_off_recipes_above(fake: FakeClassifier, limit: int) -> list[int]:
    """Make recipe requests above ``limit`` cut off; return the size of every request."""
    original = fake.classify_recipes
    sizes: list[int] = []

    def limited(recipes):
        sizes.append(len(recipes))
        if len(recipes) > limit:
            raise LlmTruncatedError("Anthropic")
        return original(recipes)

    fake.classify_recipes = limited  # type: ignore[method-assign]
    return sizes


def test_a_cut_off_ingredient_batch_is_halved_until_it_fits(
    harness: Harness,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    caplog: pytest.LogCaptureFixture,
) -> None:
    keys = [f"item {index}" for index in range(8)]
    fake_mealie.add_recipe("Soup", keys)
    fake_classifier.cut_off_above = 2
    harness.link()
    with caplog.at_level(logging.WARNING):
        result = harness.run()
    sizes = [len(items) for items in _requests(fake_classifier, "ingredients")]
    assert sizes == [8, 4, 2, 2, 4, 2, 2]
    assert set(result.ingredients) == set(keys)
    assert (result.recipes_failed, result.ingredients_failed) == (False, False)
    assert _warnings(caplog) == []


def test_a_cut_off_recipe_batch_is_halved_until_it_fits(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(5):
        fake_mealie.add_recipe(f"Recipe {index}", ["rice"])
    sizes = _cut_off_recipes_above(fake_classifier, 2)
    harness.link()
    result = harness.run()
    assert sizes == [5, 2, 3, 1, 2]
    assert len(result.meal_fit) == 5
    assert (result.recipes_failed, result.ingredients_failed) == (False, False)


@pytest.mark.parametrize(("count", "requests"), [(1, 1), (8, 4)])
def test_ingredients_still_cut_off_at_one_key_fail_the_step_without_looping(
    harness: Harness,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    caplog: pytest.LogCaptureFixture,
    count: int,
    requests: int,
) -> None:
    fake_mealie.add_recipe("Soup", [f"item {index}" for index in range(count)])
    fake_classifier.cut_off_above = 0
    harness.link()
    with caplog.at_level(logging.WARNING):
        result = harness.run()
    assert len(_requests(fake_classifier, "ingredients")) == requests
    assert (result.recipes_failed, result.ingredients_failed) == (False, True)
    assert _warnings(caplog) == [_warning("ingredients", "LlmTruncatedError")]


def test_a_single_recipe_still_cut_off_ends_the_run_after_one_request(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    sizes = _cut_off_recipes_above(fake_classifier, 0)
    harness.link()
    result = harness.run()
    assert sizes == [1]
    assert (result.recipes_failed, result.ingredients_failed) == (True, False)
    assert _requests(fake_classifier, "ingredients") == []


def test_a_half_stored_before_a_later_failure_stays_stored(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["a", "b", "c", "d"])
    fake_classifier.cut_off_above = 2
    original = fake_classifier.classify_ingredients

    def flaky(keys):
        fake_classifier.fail_ingredients = keys[0] == "c"
        return original(keys)

    fake_classifier.classify_ingredients = flaky  # type: ignore[method-assign]
    harness.link()
    result = harness.run()
    assert result.ingredients_failed is True
    assert set(ClassificationRepository(harness.session).ingredient_rows()) == {"a", "b"}


@pytest.mark.parametrize("step", ["recipes", "ingredients"])
def test_a_failed_step_logs_one_warning_without_the_key_or_message(
    harness: Harness,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    caplog: pytest.LogCaptureFixture,
    step: str,
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.fail = step == "recipes"
    fake_classifier.fail_ingredients = step == "ingredients"
    harness.link()
    with caplog.at_level(logging.WARNING):
        harness.run()
    assert _warnings(caplog) == [_warning(step, "LlmUnavailableError")]
    assert KEY not in caplog.text
    assert "is unavailable" not in caplog.text


def test_a_failed_suggestion_logs_both_steps(
    harness: Harness, fake_classifier: FakeClassifier, caplog: pytest.LogCaptureFixture
) -> None:
    harness.link()
    fake_classifier.fail = True
    with caplog.at_level(logging.WARNING):
        result = harness.service.classify_suggestion("Stew", ["beef"])
    assert (result.meals, dict(result.ingredients)) == (None, {})
    assert _warnings(caplog) == [
        _warning("recipes", "LlmUnavailableError"),
        _warning("ingredients", "LlmUnavailableError"),
    ]
    assert KEY not in caplog.text


def test_cut_off_suggestion_keys_are_split(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    harness.link()
    fake_classifier.cut_off_above = 1
    result = harness.service.classify_suggestion("Stew", ["beef", "leek"])
    assert set(result.ingredients) == {"beef", "leek"}
    assert [len(items) for items in _requests(fake_classifier, "ingredients")] == [2, 1, 1]


def test_dish_names_are_stored_once_and_redone_only_on_change(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    soup = fake_mealie.add_recipe("Leek Soup", ["leek"])
    fake_mealie.add_recipe("Beef Stew", ["beef"])
    fake_classifier.dish_name("Leek Soup", "leek soup")
    harness.link()
    result = harness.run()
    assert sorted(result.dish_names.values()) == ["beef stew", "leek soup"]
    assert result.dishes_failed is False
    assert [sorted(items) for items in _requests(fake_classifier, "dishes")] == [
        ["Beef Stew", "Leek Soup"]
    ]
    harness.run()
    assert len(_requests(fake_classifier, "dishes")) == 1
    fake_mealie.update_recipe(soup, servings=6)
    harness.run()
    assert _requests(fake_classifier, "dishes")[1:] == [("Leek Soup",)]


def test_dish_names_of_removed_recipes_are_purged(
    harness: Harness, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Leek Soup", ["leek"])
    stew = fake_mealie.add_recipe("Beef Stew", ["beef"])
    harness.link()
    harness.run()
    fake_mealie.delete_recipe(soup)
    result = harness.run()
    assert set(ClassificationRepository(harness.session).dish_rows()) == {stew.id}
    assert set(result.dish_names) == {stew.id}


def test_dish_batches_hold_at_most_50_recipes(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    assert DISH_BATCH_SIZE == 50
    for index in range(51):
        fake_mealie.add_recipe(f"Recipe {index:02d}", ["rice"])
    harness.link()
    harness.run()
    assert [len(items) for items in _requests(fake_classifier, "dishes")] == [50, 1]


def test_a_cut_off_dish_batch_is_halved_until_it_fits(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(5):
        fake_mealie.add_recipe(f"Recipe {index}", ["rice"])
    fake_classifier.dishes_cut_off_above = 2
    harness.link()
    result = harness.run()
    assert [len(items) for items in _requests(fake_classifier, "dishes")] == [5, 2, 3, 1, 2]
    assert len(result.dish_names) == 5
    assert result.dishes_failed is False


def test_each_dish_request_is_committed_before_the_next_and_none_is_open_across_one(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    for index in range(51):
        fake_mealie.add_recipe(f"Recipe {index:02d}", ["rice"])
    harness.link()
    original = fake_classifier.classify_dish_names
    open_changes: list[bool] = []
    stored: list[int] = []

    def watching(items):
        open_changes.append(bool(harness.session.new or harness.session.dirty))
        stored.append(len(ClassificationRepository(harness.session).dish_rows()))
        return original(items)

    fake_classifier.classify_dish_names = watching  # type: ignore[method-assign]
    harness.run()
    assert open_changes == [False, False]
    assert stored == [0, 50]


def test_a_dish_name_failure_keeps_stored_names_and_gives_the_notice(
    harness: Harness,
    fake_mealie: FakeMealie,
    fake_classifier: FakeClassifier,
    caplog: pytest.LogCaptureFixture,
) -> None:
    for index in range(51):
        fake_mealie.add_recipe(f"Recipe {index:02d}", ["rice"])
    harness.link()
    original = fake_classifier.classify_dish_names
    calls: list[int] = []

    def flaky(items):
        calls.append(len(items))
        fake_classifier.fail_dishes = len(calls) == 2
        return original(items)

    fake_classifier.classify_dish_names = flaky  # type: ignore[method-assign]
    with caplog.at_level(logging.WARNING):
        result = harness.run()
    assert (result.recipes_failed, result.ingredients_failed, result.dishes_failed) == (
        False,
        False,
        True,
    )
    assert len(result.dish_names) == DISH_BATCH_SIZE
    assert len(ClassificationRepository(harness.session).dish_rows()) == DISH_BATCH_SIZE
    assert failure_message(result, "Anthropic") == (
        "Couldn't classify some recipes with Anthropic; they can fill any meal for now."
    )
    assert _warnings(caplog) == [_warning("dishes", "LlmUnavailableError")]
    assert KEY not in caplog.text


def test_dishes_are_named_after_recipes_and_ingredients(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_classifier.fail_ingredients = True
    harness.link()
    result = harness.run()
    assert (result.ingredients_failed, result.dishes_failed) == (True, False)
    assert _requests(fake_classifier, "dishes") == []


def test_name_dish_returns_the_name_and_stores_nothing(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    harness.link()
    fake_classifier.dish_name("Easy Fried Rice", "fried rice")
    assert harness.service.name_dish("Easy Fried Rice") == DishNameResult("fried rice", False)
    assert _requests(fake_classifier, "dishes") == [("Easy Fried Rice",)]
    assert ClassificationRepository(harness.session).dish_rows() == {}


def test_name_dish_without_a_provider_makes_no_request(
    harness: Harness, fake_classifier: FakeClassifier
) -> None:
    assert harness.service.name_dish("Soup") == DishNameResult(None, False)
    assert fake_classifier.requests == []


def test_name_dish_failure_is_reported_and_logged_without_raising(
    harness: Harness, fake_classifier: FakeClassifier, caplog: pytest.LogCaptureFixture
) -> None:
    harness.link()
    fake_classifier.fail_dishes = True
    with caplog.at_level(logging.WARNING):
        result = harness.service.name_dish("Soup")
    assert result == DishNameResult(None, True)
    assert _warnings(caplog) == [_warning("dishes", "LlmUnavailableError")]
    assert KEY not in caplog.text


def test_name_dish_with_a_title_the_reply_leaves_out_is_not_a_failure(
    harness: Harness, fake_classifier: FakeClassifier, caplog: pytest.LogCaptureFixture
) -> None:
    harness.link()
    fake_classifier.dish_name("!!!", "x" * 81)
    with caplog.at_level(logging.WARNING):
        result = harness.service.name_dish("!!!")
    assert result == DishNameResult(None, False)
    assert _warnings(caplog) == []
