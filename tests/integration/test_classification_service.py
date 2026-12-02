"""``ClassificationService`` against a real temp SQLite, ``FakeMealie`` and ``FakeClassifier``."""

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi import FastAPI
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import FixedClock
from mealie_manager.db.repositories import ClassificationRepository, LlmProviderRepository
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.models import Meal
from mealie_manager.security import encrypt
from mealie_manager.services.classification import (
    INGREDIENT_BATCH_SIZE,
    RECIPE_BATCH_SIZE,
    ClassificationResult,
    ClassificationService,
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


def test_batches_hold_at_most_50_recipes_and_200_keys(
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


def test_201_keys_give_two_ingredient_requests(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Big", [f"ingredient {index:03d}" for index in range(201)])
    harness.link()
    harness.run()
    keys = _requests(fake_classifier, "ingredients")
    assert [len(items) for items in keys] == [INGREDIENT_BATCH_SIZE, 1]
    assert keys[0][0] == "ingredient 000"
    assert keys[1] == ("ingredient 200",)


def test_nothing_pending_makes_no_request(
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek", "stock"])
    harness.link()
    harness.run()
    made = len(fake_classifier.requests)
    assert made == 2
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
    assert result.failed is False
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
    assert stale.failed is True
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
    assert result.failed is True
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
    assert result.failed is True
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
    harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    LlmProviderRepository(harness.session).upsert("anthropic", "not-a-valid-secret", "m1")
    harness.session.commit()
    result = harness.run()
    assert result.failed is True
    assert fake_classifier.requests == []


def test_a_hostile_reply_stores_labels_only(
    app: FastAPI, harness: Harness, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    fake_mealie.add_recipe("Soup", ["leek", "stock"])
    fake_mealie.add_recipe("Stew", ["beef"])
    fake_classifier.hostile = True
    harness.link()
    result = harness.run()
    assert result.failed is False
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
    assert result.failed is False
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
