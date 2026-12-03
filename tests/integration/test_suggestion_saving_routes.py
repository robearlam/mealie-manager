"""Suggestion cards: saving line, chips and pills, states and unchanged contract (F06, F17)."""

from fastapi.testclient import TestClient

from tests.acceptance.helpers import (
    Page,
    add_page,
    link_provider,
    page,
    post_plan,
    set_planning,
    suggestion_id,
    suggestions,
)
from tests.fakes.fake_llm import FakeClassifier, FakeUrlFinder
from tests.fakes.fake_mealie import FakeMealie, ScrapeResult

URL_A = "https://www.bbcgoodfood.com/recipes/chicken-onion"
URL_B = "https://www.bbcgoodfood.com/recipes/chicken-beans"
HX = {"HX-Request": "true"}


def _library(fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "rice"])
    fake_mealie.add_recipe("Chicken fajitas", ["chicken", "peppers"])


def _plan(client: TestClient, fake_finder: FakeUrlFinder, *urls: str, days: int = 3) -> Page:
    fake_finder.urls = list(urls)
    link_provider(client)
    return page(post_plan(client, start="2026-12-01", days=days, people=2))


def test_approve_partial_still_carries_the_saving_of_remaining_cards(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    add_page(fake_mealie, URL_A, "Chicken rice bowl", ["chicken", "rice"])
    add_page(fake_mealie, URL_B, "Chicken beans", ["chicken", "beef", "carrot"])
    doc = _plan(logged_in_client, fake_finder, URL_A, URL_B, days=2)
    assert [item.text for item in doc.all("suggestion-saving")] == [
        f"{chr(0x2212)}2 ingredients to buy",
        "no change to the shopping list",
    ]
    first = suggestion_id(suggestions(doc)[0])

    after = page(logged_in_client.post(f"/suggestions/{first}/approve", headers=HX))

    (remaining,) = after.all("suggestion-saving")
    assert remaining.text == "no change to the shopping list"


def test_reviewed_cards_show_state_and_no_saving_or_forms(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _library(fake_mealie)
    add_page(fake_mealie, URL_A, "Chicken onion", ["chicken", "onion"])
    add_page(fake_mealie, URL_B, "Chicken beans", ["chicken", "beans"])
    doc = _plan(logged_in_client, fake_finder, URL_A, URL_B)
    first, second = (suggestion_id(item) for item in suggestions(doc))

    logged_in_client.post(f"/suggestions/{first}/approve", headers=HX)
    after = page(logged_in_client.post(f"/suggestions/{second}/deny", headers=HX))

    assert [item.text for item in after.all("suggestion-state")] == ["Approved", "Denied"]
    assert not after.has("suggestion-saving")
    for number in (first, second):
        assert not after.has(f"approve-{number}")
        assert not after.has(f"deny-{number}")


def test_chips_for_names_the_plan_uses_and_pills_for_the_rest(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _library(fake_mealie)
    add_page(fake_mealie, URL_A, "Chicken onion", ["chicken", "onion", "salt"])
    doc = _plan(logged_in_client, fake_finder, URL_A)

    assert doc.text("suggestion-ingredients") == "chicken onion salt"
    spans = [e for e in doc.elements if e.tag == "span" and e.attrs.get("class")]
    chips = [e.text for e in spans if e.attrs["class"] == "chip"]
    pills = [e.text for e in spans if e.attrs["class"] == "pill-plain"]
    assert chips == ["chicken"]
    assert pills == ["onion", "salt"]


def test_a_staple_is_not_highlighted_though_its_canonical_name_is_in_the_plan(
    logged_in_client: TestClient,
    fake_mealie: FakeMealie,
    fake_finder: FakeUrlFinder,
    fake_classifier: FakeClassifier,
) -> None:
    set_planning(logged_in_client, staples="chicken stock")
    fake_classifier.label("chicken stock", "chicken", perishable=False)
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    add_page(fake_mealie, URL_A, "Chicken rice soup", ["chicken stock", "rice"])
    doc = _plan(logged_in_client, fake_finder, URL_A, days=1)

    spans = {e.text: e for e in doc.elements if e.tag == "span" and e.attrs.get("class")}
    assert spans["chicken stock"].attrs["class"] == "pill-plain"
    assert "data-shared" not in spans["chicken stock"].attrs
    assert spans["rice"].attrs["class"] == "chip"
    assert spans["rice"].attrs.get("data-shared") == "true"


def test_servings_are_shown_only_when_known_and_saving_always(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _library(fake_mealie)
    add_page(fake_mealie, URL_A, "Chicken onion", ["chicken", "onion"], servings=4)
    fake_mealie.pages[URL_B] = ScrapeResult("Chicken beans", ["chicken", "beans"], None, URL_B)
    doc = _plan(logged_in_client, fake_finder, URL_A, URL_B)

    assert [item.text for item in doc.all("suggestion-servings")] == ["Serves 4"]
    assert len(doc.all("suggestion-saving")) == 2


def test_placement_line_for_fill(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _library(fake_mealie)
    add_page(fake_mealie, URL_A, "Chicken onion", ["chicken", "onion"])
    doc = _plan(logged_in_client, fake_finder, URL_A)
    assert doc.text("suggestion-placement").startswith("Would fill ")
    assert doc.text("suggestion-placement").endswith(" · dinner (empty)")


def test_placement_line_for_swap(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    fake_mealie.add_recipe("Beef stew", ["beef", "carrot"])
    add_page(fake_mealie, URL_A, "Chicken rice", ["chicken", "rice"])
    doc = _plan(logged_in_client, fake_finder, URL_A, days=2)
    assert doc.text("suggestion-placement") == "Swap for Tue 01 Dec · dinner (Beef stew)"


def test_placement_line_for_extra_option(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    fake_mealie.add_recipe("Chicken and rice", ["chicken", "rice"])
    add_page(fake_mealie, URL_A, "Beef", ["chicken", "beef", "carrot"])
    doc = _plan(logged_in_client, fake_finder, URL_A, days=1)
    assert doc.text("suggestion-saving") == "no change to the shopping list"
    assert doc.text("suggestion-placement") == "Shares ingredients · no slot to improve"


def test_card_keeps_its_contract_attributes(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_finder: FakeUrlFinder
) -> None:
    _library(fake_mealie)
    add_page(fake_mealie, URL_A, "Chicken onion", ["chicken", "onion"])
    doc = _plan(logged_in_client, fake_finder, URL_A)
    (card,) = suggestions(doc)
    number = suggestion_id(card)
    assert card.get("data-status") == "pending"
    assert card.get("data-placement-kind") == "fill"
    assert card.get("data-placement").endswith("-dinner")
    assert doc.text("suggestion-url") == URL_A
    assert doc.one("suggestion-title").get("href") == URL_A
    assert doc.one("suggestion-title").get("rel") == "noopener noreferrer"
    assert doc.text("suggestion-site") == "www.bbcgoodfood.com"
    for verb in ("approve", "deny"):
        form = doc.one(f"{verb}-{number}")
        assert form.get("hx-post") == f"/suggestions/{number}/{verb}"
        assert form.get("hx-target") == "#plan-grid"
        assert form.get("hx-swap") == "outerHTML"
