import re
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.db.repositories import RecipeCacheRepository
from mealie_manager.domain.models import RecipeDetail
from mealie_manager.services.library import LibraryService
from tests.acceptance.helpers import kind, link_provider, page, post_plan, slot, slots
from tests.fakes.fake_mealie import FakeMealie

OPTION = re.compile(r"^option-")
NOT_ALLOWED = "That recipe can't be used in this slot"


def _library(app: FastAPI, fake: FakeMealie) -> tuple[Any, LibraryService]:
    session = app.state.session_factory()
    client = MealieClient(fake.base_url, fake.api_key, fake.transport)
    return session, LibraryService(session, client)


def _option_ids(response: Any) -> set[str]:
    return {e.testid.removeprefix("option-") for e in page(response).matching(OPTION)}


def _base(doc: Any, day: str = "2026-12-01", meal: str = "dinner") -> str:
    href: str = doc.one(f"swap-{day}-{meal}").get("href")
    return href.removesuffix("/options")


def test_refresh_stores_sorted_tags_and_picks_up_a_change(
    app: FastAPI, fake_mealie: FakeMealie
) -> None:
    recipe = fake_mealie.add_recipe("Soup", ["salt"], tags=["Lunch", "Breakfast"], categories=["X"])
    session, library = _library(app, fake_mealie)
    with session:
        (first,) = library.refresh()
        assert first.tags == frozenset({"lunch", "breakfast", "x"})
        assert RecipeCacheRepository(session).all()[0].tags == ["breakfast", "lunch", "x"]
        fake_mealie.update_recipe(recipe, tags=["Dinner"], categories=[])
        (second,) = library.refresh()
        assert second.tags == frozenset({"dinner"})


def test_add_stores_the_details_tags(app: FastAPI, fake_mealie: FakeMealie) -> None:
    session, library = _library(app, fake_mealie)
    with session:
        library.add(
            RecipeDetail("1", "a", "A", None, None, "2026-01-01", (), frozenset({"breakfast"}))
        )
        session.commit()
        (recipe,) = library.cached()
        assert recipe.tags == frozenset({"breakfast"})


def test_options_and_forced_swap_follow_tags_and_meal(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Plain", ["plain"])
    fake_mealie.add_recipe("Stew", ["stew"], tags=["Dinner"])
    fake_mealie.add_recipe("Other", ["other"])
    sauce = fake_mealie.add_recipe("Sauce", ["sauce"], tags=["Not a meal"])
    pancakes = fake_mealie.add_recipe("Pancakes", ["flour"], categories=["Breakfast"])
    doc = page(post_plan(logged_in_client, days=1))
    base = _base(doc)
    ids = _option_ids(logged_in_client.get(f"{base}/options"))
    assert sauce.id not in ids
    assert pancakes.id not in ids
    assert ids
    for forced in (sauce.id, pancakes.id):
        response = logged_in_client.post(f"{base}/swap", data={"recipe_id": forced})
        assert response.status_code == 422
        assert page(response).text("edit-status") == NOT_ALLOWED


def test_a_slot_with_no_eligible_recipe_is_empty(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    fake_mealie.add_recipe("Pancakes", ["flour"], tags=["Breakfast"])
    doc = page(post_plan(logged_in_client, days=1))
    assert kind(slot(doc, "2026-12-01")) == "empty"


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_unlinking_the_provider_ignores_stored_labels_but_tags_still_apply(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: Any, seed: int
) -> None:
    fake_mealie.add_recipe("Mousse", ["chocolate"])
    fake_mealie.add_recipe("Sauce", ["garlic"], tags=["Not a meal"])
    fake_classifier.meal_fit("Mousse")
    link_provider(logged_in_client)
    linked = post_plan(logged_in_client, days=2, seed=seed)
    assert all(kind(e) == "empty" for e in slots(page(linked)).values())

    logged_in_client.post("/settings/providers/anthropic/delete")
    unlinked = post_plan(logged_in_client, days=2, seed=seed)

    kinds = sorted(kind(e) for e in slots(page(unlinked)).values())
    assert kinds == ["empty", "recipe"]
    assert "Mousse" in " ".join(e.text for e in slots(page(unlinked)).values())
    assert "Sauce" not in " ".join(e.text for e in slots(page(unlinked)).values())
