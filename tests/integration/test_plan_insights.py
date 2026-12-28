import re
from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    post_plan,
    recipe_id,
    suggestion_id,
    suggestions,
)
from tests.acceptance.preference_helpers import (
    LOW_CAL,
    LOWER_CALORIE,
    LOWER_COST,
    chips,
    make_plan,
)

HX = {"HX-Request": "true"}
SHARED = re.compile(r"^shared-")
TIMES = chr(0xD7)


def _figures(doc: Any) -> tuple[str, str, str]:
    return (
        doc.text("summary-to-buy"),
        doc.text("summary-shared"),
        doc.text("summary-leftovers"),
    )


def _library(fake_mealie: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])
    fake_mealie.add_recipe("Pepper fried rice", ["rice", "peppers", "egg", "soy sauce"])


@pytest.mark.parametrize("headers", [{}, HX], ids=["full-page", "htmx"])
def test_clearing_a_slot_refreshes_the_figures(
    logged_in_client: Any, fake_mealie: Any, headers: dict[str, str]
) -> None:
    _library(fake_mealie)
    created = post_plan(logged_in_client, days=2)
    doc = page(created)
    assert _figures(doc) == ("5", "3", "0")
    assert len(doc.matching(SHARED)) == 6

    response = logged_in_client.post(
        doc.one("clear-2026-12-02-dinner").get("action"), headers=headers
    )

    after = page(response)
    assert _figures(after) == ("4", "0", "0")
    assert after.matching(SHARED) == []
    reloaded = page(logged_in_client.get(f"/plans/{plan_id(created)}"))
    assert _figures(reloaded) == ("4", "0", "0")


def test_regenerate_keeps_the_summary_consistent(logged_in_client: Any, fake_mealie: Any) -> None:
    _library(fake_mealie)
    pid = plan_id(post_plan(logged_in_client, days=2))

    response = logged_in_client.post(f"/plans/{pid}/regenerate")

    doc = page(response)
    assert _figures(doc) == ("5", "3", "0")
    assert {e.text for e in doc.matching(SHARED)} >= {f"rice {TIMES}2", f"peppers {TIMES}2"}


def _level_library(fake_mealie: Any) -> None:
    for name in ("Chicken salad", "Lentil soup"):
        fake_mealie.add_recipe(name, [name.split()[0].lower()], calories=LOW_CAL)


@pytest.mark.parametrize("headers", [{}, HX], ids=["full-page", "htmx"])
def test_clearing_a_slot_refreshes_the_level_figure(
    logged_in_client: Any, fake_mealie: Any, headers: dict[str, str]
) -> None:
    _level_library(fake_mealie)
    created = make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE])
    assert page(created).text("summary-lower-calorie") == "2 of 2 meals low calorie"

    first = logged_in_client.post(
        page(created).one("clear-2026-12-01-dinner").get("action"), headers=headers
    )

    assert page(first).text("summary-lower-calorie") == "1 of 1 meals low calorie"
    assert chips(first)["slot-2026-12-01-dinner"] == {}
    assert chips(first)["slot-2026-12-02-dinner"] == {"calorie": "Low calorie"}
    second = logged_in_client.post(
        page(first).one("clear-2026-12-02-dinner").get("action"), headers=headers
    )
    assert page(second).text("summary-lower-calorie") == "0 of 0 meals low calorie"
    assert all(found == {} for found in chips(second).values())


@pytest.mark.parametrize("headers", [{}, HX], ids=["full-page", "htmx"])
def test_regenerate_keeps_the_level_figure_in_step_with_the_chips(
    logged_in_client: Any, fake_mealie: Any, headers: dict[str, str]
) -> None:
    _level_library(fake_mealie)
    fake_mealie.add_recipe("Cheese toastie", ["cheese"], calories="800 kcal")
    fake_mealie.add_recipe("Ham roll", ["ham"], calories="800 kcal")
    pid = plan_id(make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE]))

    response = logged_in_client.post(f"/plans/{pid}/regenerate", headers=headers)
    if headers:
        response = logged_in_client.get(f"/plans/{pid}")

    shown = [found["calorie"] for found in chips(response).values()]
    low = shown.count("Low calorie")
    assert len(shown) == 2
    assert page(response).text("summary-lower-calorie") == f"{low} of 2 meals low calorie"


def test_approving_a_suggestion_adds_its_chip_and_counts_it(
    logged_in_client: Any, fake_mealie: Any, fake_finder: Any
) -> None:
    fake_mealie.add_recipe("Chicken salad", ["chicken", "lettuce"], calories=LOW_CAL)
    url = "https://www.bbcgoodfood.com/recipes/chicken-soup"
    add_page(fake_mealie, url, "Chicken soup", ["chicken", "leek"])
    fake_mealie.pages[url].calories = LOW_CAL
    fake_finder.urls = [url]
    link_provider(logged_in_client)
    created = page(make_plan(logged_in_client, days=2, preferences=[LOWER_CALORIE]))
    assert created.text("summary-lower-calorie") == "1 of 1 meals low calorie"
    number = suggestion_id(suggestions(created)[0])

    after = logged_in_client.post(f"/suggestions/{number}/approve", headers=HX)

    assert [found for found in chips(after).values() if found] == [{"calorie": "Low calorie"}] * 2
    assert page(after).text("summary-lower-calorie") == "2 of 2 meals low calorie"


def test_lower_cost_counts_no_meal_and_shows_no_chip_without_a_cost_level(
    logged_in_client: Any, fake_mealie: Any
) -> None:
    _level_library(fake_mealie)
    link_provider(logged_in_client)

    response = make_plan(logged_in_client, days=2, preferences=[LOWER_COST])

    assert page(response).text("summary-lower-cost") == "0 of 2 meals low cost"
    assert not page(response).has("level-cost")


def test_swap_updates_the_chips(logged_in_client: Any, fake_mealie: Any) -> None:
    _library(fake_mealie)
    other = fake_mealie.add_recipe("Lamb couscous", ["lamb", "couscous", "mint", "feta"])
    doc = page(post_plan(logged_in_client, days=2))
    assert _figures(doc) == ("5", "3", "0")
    assert doc.text("shared-rice") == f"rice {TIMES}2"
    base = doc.one("swap-2026-12-02-dinner").get("href").removesuffix("/options")

    response = logged_in_client.post(f"{base}/swap", data={"recipe_id": other.id}, headers=HX)

    after = page(response)
    assert _figures(after) == ("8", "0", "0")
    assert after.matching(SHARED) == []
    assert recipe_id(after.one("slot-2026-12-02-dinner")) == other.id
