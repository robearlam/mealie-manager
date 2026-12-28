import datetime as dt

import pytest
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieAuthError, MealieClient
from mealie_manager.db.models import RecipeAiLevels
from mealie_manager.db.repositories import ClassificationRepository, RecipeCacheRepository
from mealie_manager.domain.levels import RecipeLevels, stored_levels
from mealie_manager.domain.models import Meal
from mealie_manager.services.library import LibraryService, MealieNotConnectedError
from tests.fakes.fake_mealie import FakeMealie


def _session(app: FastAPI) -> Session:
    session: Session = app.state.session_factory()
    return session


def _service(session: Session, fake: FakeMealie, key: str | None = None) -> LibraryService:
    return LibraryService(session, MealieClient(fake.base_url, key or fake.api_key, fake.transport))


def _detail_gets(fake: FakeMealie) -> list[str]:
    return [
        r.url.path
        for r in fake.requests
        if r.url.path.startswith("/api/recipes/") and r.method == "GET"
    ]


def test_refresh_pages_through_a_library_of_205(app: FastAPI, fake_mealie: FakeMealie) -> None:
    for index in range(205):
        fake_mealie.add_recipe(f"Recipe {index}", [f"item {index}"])
    with _session(app) as session:
        recipes = _service(session, fake_mealie).refresh()
        assert len(recipes) == 205
        assert len(RecipeCacheRepository(session).all()) == 205
    pages = [r.url.params["page"] for r in fake_mealie.requests if r.url.path == "/api/recipes"]
    assert pages == ["1", "2", "3"]
    assert len(_detail_gets(fake_mealie)) == 205


def test_refresh_stores_servings_url_and_ingredient_keys(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe(
        "Soup",
        ["2 Red Onions", "1 cup flour", "salt", "salt"],
        servings=4,
        org_url="https://x.test/soup",
        foods={"2 Red Onions": "Red Onion"},
    )
    with _session(app) as session:
        (recipe,) = _service(session, fake_mealie).refresh()
    assert (recipe.name, recipe.slug, recipe.servings) == ("Soup", "soup", 4)
    assert recipe.org_url == "https://x.test/soup"
    assert recipe.ingredient_keys == frozenset({"red onion", "flour", "salt"})


def test_second_refresh_fetches_no_detail(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        fake_mealie.requests.clear()
        assert len(service.refresh()) == 2
    assert _detail_gets(fake_mealie) == []


def test_only_changed_recipes_are_fetched(app: FastAPI, fake_mealie: FakeMealie) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        fake_mealie.update_recipe(soup, ingredients=["onion"])
        fake_mealie.requests.clear()
        recipes = {recipe.name: recipe for recipe in service.refresh()}
    assert _detail_gets(fake_mealie) == ["/api/recipes/soup"]
    assert recipes["Soup"].ingredient_keys == frozenset({"onion"})
    assert recipes["Stew"].ingredient_keys == frozenset({"beef"})


def test_deleted_recipes_leave_the_cache(app: FastAPI, fake_mealie: FakeMealie) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        fake_mealie.delete_recipe(soup)
        assert [recipe.name for recipe in service.refresh()] == ["Stew"]
        assert [row.name for row in RecipeCacheRepository(session).all()] == ["Stew"]


def test_not_connected_raises_with_the_user_message(app: FastAPI) -> None:
    with _session(app) as session, pytest.raises(MealieNotConnectedError) as info:
        LibraryService(session, None).refresh()
    assert info.value.user_message == "Connect Mealie in Settings first"


def test_malformed_list_entry_is_skipped_and_reported(
    app: FastAPI, fake_mealie: FakeMealie, caplog: pytest.LogCaptureFixture
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    fake_mealie.add_malformed_list_entry()
    with _session(app) as session, caplog.at_level("WARNING"):
        service = _service(session, fake_mealie)
        recipes = service.refresh()
        assert sorted(recipe.name for recipe in recipes) == ["Soup", "Stew"]
        assert len(RecipeCacheRepository(session).all()) == 2
    assert service.problems == ("Skipped 1 recipe(s) the list could not read",)
    assert any(record.levelname == "WARNING" for record in caplog.records)


def test_failed_detail_is_skipped_and_reported(
    app: FastAPI, fake_mealie: FakeMealie, caplog: pytest.LogCaptureFixture
) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    fake_mealie.fail_detail_on("stew")
    with _session(app) as session, caplog.at_level("WARNING"):
        service = _service(session, fake_mealie)
        assert [recipe.name for recipe in service.refresh()] == ["Soup"]
    assert service.problems == ("Skipped Stew: Mealie returned an error (500)",)
    assert any("Stew" in record.getMessage() for record in caplog.records)


def test_failed_detail_keeps_the_previous_cached_row(app: FastAPI, fake_mealie: FakeMealie) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        fake_mealie.update_recipe(soup, ingredients=["onion"])
        fake_mealie.fail_detail_on("soup")
        recipes = {recipe.name: recipe for recipe in service.refresh()}
    assert recipes["Soup"].ingredient_keys == frozenset({"leek"})
    assert recipes["Stew"].ingredient_keys == frozenset({"beef"})
    assert len(service.problems) == 1


def test_problems_reset_on_a_clean_refresh(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.fail_detail_on("soup")
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        assert service.problems
        fake_mealie.allow_detail_on("soup")
        assert [recipe.name for recipe in service.refresh()] == ["Soup"]
        assert service.problems == ()


def test_full_detail_reads_every_recipe_and_refreshes_tags(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        soup.tags = ["Not a meal"]
        soup.categories = ["Side"]
        fake_mealie.requests.clear()
        recipes = {recipe.name: recipe for recipe in service.refresh(full_detail=True)}
    assert sorted(_detail_gets(fake_mealie)) == ["/api/recipes/soup", "/api/recipes/stew"]
    assert recipes["Soup"].tags == frozenset({"not a meal", "side"})
    assert not service.detail_failed


def test_detail_failed_is_reported_and_resets(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    stew = fake_mealie.add_recipe("Stew", ["beef"])
    fake_mealie.fail_detail_on("stew")
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh(full_detail=True)
        assert service.detail_failed
        assert len(service.problems) == 1
        fake_mealie.allow_detail_on("stew")
        service.refresh(full_detail=True)
        assert not service.detail_failed
        fake_mealie.update_recipe(stew, ingredients=["lamb"])
        fake_mealie.fail_detail_on("stew")
        service.refresh()
        assert service.detail_failed


def test_auth_error_on_full_detail_fails_the_refresh(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.fail_detail_on("soup", status=401)
    with _session(app) as session:
        service = _service(session, fake_mealie)
        with pytest.raises(MealieAuthError):
            service.refresh(full_detail=True)
        assert not service.detail_failed


def test_auth_error_on_detail_fails_the_refresh(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    fake_mealie.fail_detail_on("soup", status=401)
    with _session(app) as session, pytest.raises(MealieAuthError):
        _service(session, fake_mealie).refresh()


def test_added_recipe_is_cached_and_survives_a_refresh(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Soup", ["2 leeks", "salt"], servings=3, org_url="https://x.test/soup")
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with _session(app) as session:
        service = LibraryService(session, client)
        service.add(client.get_recipe("soup"))
        session.commit()
        (recipe,) = service.cached()
        assert (recipe.name, recipe.servings, recipe.org_url) == ("Soup", 3, "https://x.test/soup")
        assert "leek" in " ".join(recipe.ingredient_keys)
        assert [r.id for r in service.refresh()] == [recipe.id]
        assert len(RecipeCacheRepository(session).all()) == 1
    client.close()


def test_refresh_purges_classifications_of_recipes_missing_from_mealie(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    stew = fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        repo = ClassificationRepository(session)
        repo.upsert_recipes(
            {soup.id: (frozenset({Meal.DINNER}), None), stew.id: (frozenset(), None)},
            dt.datetime(2026, 11, 30, tzinfo=dt.UTC),
        )
        session.commit()
        fake_mealie.delete_recipe(soup)
        service.refresh()
        assert set(repo.recipe_rows()) == {stew.id}


def test_levels_are_stored_and_cleared_when_the_figures_change(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"], calories="350 kcal", protein="32 g")
    with _session(app) as session:
        service = _service(session, fake_mealie)
        (recipe,) = service.refresh()
        assert recipe.levels == stored_levels("low", "high")
        soup.calories, soup.protein = None, "n/a"
        fake_mealie.update_recipe(soup)
        (recipe,) = service.refresh()
        assert recipe.levels == RecipeLevels()
    assert fake_mealie.writes == []


def test_added_recipe_has_its_levels(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"], calories="800", protein="12 g")
    client = MealieClient(fake_mealie.base_url, fake_mealie.api_key, fake_mealie.transport)
    with _session(app) as session:
        service = LibraryService(session, client)
        service.add(client.get_recipe("soup"))
        session.commit()
        (recipe,) = service.cached()
    client.close()
    assert recipe.levels == stored_levels("high", "medium")


def test_refresh_purges_ai_levels_of_recipes_missing_from_mealie(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    soup = fake_mealie.add_recipe("Soup", ["leek"])
    stew = fake_mealie.add_recipe("Stew", ["beef"])
    with _session(app) as session:
        service = _service(session, fake_mealie)
        service.refresh()
        now = dt.datetime(2026, 11, 30, tzinfo=dt.UTC)
        session.add_all([RecipeAiLevels(mealie_id=r.id, classified_at=now) for r in (soup, stew)])
        session.commit()
        fake_mealie.delete_recipe(soup)
        service.refresh()
        assert list(session.scalars(select(RecipeAiLevels.mealie_id))) == [stew.id]


def test_failure_keeps_the_old_cache(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    with _session(app) as session:
        _service(session, fake_mealie).refresh()
        fake_mealie.add_recipe("Stew", ["beef"])
        with pytest.raises(MealieAuthError):
            _service(session, fake_mealie, key="wrong").refresh()
        assert [row.name for row in RecipeCacheRepository(session).all()] == ["Soup"]
