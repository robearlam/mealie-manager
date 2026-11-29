import pytest
from fastapi import FastAPI
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieAuthError, MealieClient
from mealie_manager.db.repositories import RecipeCacheRepository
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


def test_failure_keeps_the_old_cache(app: FastAPI, fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Soup", ["leek"])
    with _session(app) as session:
        _service(session, fake_mealie).refresh()
        fake_mealie.add_recipe("Stew", ["beef"])
        with pytest.raises(MealieAuthError):
            _service(session, fake_mealie, key="wrong").refresh()
        assert [row.name for row in RecipeCacheRepository(session).all()] == ["Soup"]
