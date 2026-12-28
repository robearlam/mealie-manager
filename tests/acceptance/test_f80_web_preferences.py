"""Change PRD 014, C4: the web search follows the preferences and names the meals.

Contract (testing standard): each ``fake_finder.calls`` entry carries ``preferences`` and
``meals``; ``ScrapeResult`` has ``calories`` and ``protein``; preview levels from the AI are
scripted with ``fake_classifier.levels`` under the page's name. The request's fixed words are
checked by the adapter tests, not here.
"""

from typing import Any

import pytest

from tests.acceptance.helpers import (
    add_page,
    link_provider,
    page,
    plan_id,
    suggestion_id,
    suggestions,
)
from tests.acceptance.preference_helpers import (
    HIGH_CAL,
    HIGHER_PROTEIN,
    LOW_CAL,
    LOWER_CALORIE,
    chips,
    make_plan,
    slot_chips,
)

URLS = [f"https://www.seriouseats.com/web-{name}" for name in ("one", "two", "three")]
NAMES = ["Web one", "Web two", "Web three"]


def _setup(client: Any, fake_mealie: Any, fake_finder: Any, **figures: str) -> None:
    fake_mealie.add_recipe("Cheese toastie", ["bread", "cheese"], **figures)
    for url, name in zip(URLS, NAMES, strict=True):
        add_page(fake_mealie, url, name, ["chicken", "rice"])
    fake_finder.replies = [URLS]
    link_provider(client)


def _titles(response: Any) -> set[str]:
    doc = page(response)
    return {element.text for element in doc.all("suggestion-title")}


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_the_search_is_told_the_preferences_and_the_meals(
    logged_in_client, fake_mealie, fake_finder
):
    """PRD C4: a lunch plan with "Higher protein" → the request contains "high in protein" and
    "lunch" (here: what the finder is told)."""
    _setup(logged_in_client, fake_mealie, fake_finder)

    make_plan(logged_in_client, meals=["lunch"], preferences=[HIGHER_PROTEIN])

    assert fake_finder.calls
    for call in fake_finder.calls:
        assert tuple(call.preferences) == ("higher_protein",)
        assert tuple(call.meals) == ("lunch",)


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_a_badly_matching_page_is_dropped_and_asked_for_again(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C4: "Lower calorie" is ticked and the mocked LLM returns three valid pages, one
    classified high calorie → two suggestions are queued, and the app searches again for one
    more."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_classifier.levels("Web one", calorie="low")
    fake_classifier.levels("Web three", calorie="high")

    response = make_plan(logged_in_client, preferences=[LOWER_CALORIE])

    assert _titles(response) == {"Web one", "Web two"}
    assert [call.count for call in fake_finder.calls[:2]] == [3, 1]
    assert URLS[2] in fake_finder.calls[1].excluded_urls


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_a_figure_in_the_preview_wins_over_the_ai(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C4 and N1: preview levels come from nutrition figures when Mealie's scrape returns
    them, otherwise from the AI; an unknown level is kept."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_mealie.pages[URLS[0]].calories = HIGH_CAL
    fake_mealie.pages[URLS[1]].calories = LOW_CAL
    fake_classifier.levels("Web one", calorie="low")
    fake_classifier.levels("Web two", calorie="high")

    response = make_plan(logged_in_client, preferences=[LOWER_CALORIE])

    assert _titles(response) == {"Web two", "Web three"}


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_no_preference_drops_nothing_and_shows_no_chips(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C4: no preference ticked → the request and the results are as today, apart from
    naming the meals."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_classifier.levels("Web three", calorie="high")

    response = make_plan(logged_in_client)

    assert _titles(response) == set(NAMES)
    assert tuple(fake_finder.calls[0].preferences) == ()
    assert tuple(fake_finder.calls[0].meals) == ("dinner",)
    assert all(found == {} for found in chips(response).values())


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_suggestion_cards_show_the_level_chips(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """PRD C4 and N2: the suggestion card shows the same level chips as a planned recipe."""
    _setup(logged_in_client, fake_mealie, fake_finder)
    fake_mealie.pages[URLS[0]].calories = LOW_CAL
    fake_classifier.levels("Web two", calorie="medium")

    response = make_plan(logged_in_client, preferences=[LOWER_CALORIE])

    found = chips(response)
    cards = {
        name: found[card.testid]
        for card in suggestions(page(response))
        for name in NAMES
        if name in card.text
    }
    assert cards == {
        "Web one": {"calorie": "Low calorie"},
        "Web two": {"calorie": "Medium calorie (est.)"},
        "Web three": {},
    }


@pytest.mark.skip(reason="pending: F80 web preferences")
@pytest.mark.parametrize(("preferences", "placement"), [((LOWER_CALORIE,), "swap"), ((), "none")])
def test_f80_a_swap_is_offered_for_more_preference_points(
    logged_in_client, fake_mealie, fake_finder, fake_classifier, preferences, placement
):
    """PRD C4: a suggestion is shown as a swap when the swap gives the plan more preference
    points, or the same points and more reuse."""
    _setup(logged_in_client, fake_mealie, fake_finder, calories=HIGH_CAL)
    fake_finder.replies = [URLS[:1]]
    fake_classifier.levels("Web one", calorie="low")

    response = make_plan(logged_in_client, preferences=preferences)

    (card,) = suggestions(page(response))
    assert card.get("data-placement-kind") == placement


@pytest.mark.skip(reason="pending: F80 web preferences")
def test_f80_an_imported_recipe_keeps_its_levels(
    logged_in_client, fake_mealie, fake_finder, fake_classifier
):
    """Intake assumption: an imported recipe shows its levels on the slot straight away."""
    _setup(logged_in_client, fake_mealie, fake_finder, calories=HIGH_CAL)
    fake_finder.replies = [URLS[:1]]
    fake_classifier.levels("Web one", calorie="low")
    made = make_plan(logged_in_client, preferences=[LOWER_CALORIE])
    (card,) = suggestions(page(made))

    logged_in_client.post(f"/suggestions/{suggestion_id(card)}/approve")
    shown = logged_in_client.get(f"/plans/{plan_id(made)}")

    assert slot_chips(shown) == {"calorie": "Low calorie (est.)"}
    assert page(shown).text("summary-lower-calorie") == "1 of 1 meals low calorie"
