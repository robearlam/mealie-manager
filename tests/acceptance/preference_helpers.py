"""Helpers for the plan preference, description and counted-meal tests (change PRD 014).

Contract fixed by the design standard: the plan form fields ``preferences`` (repeated:
``lower_calorie``, ``higher_protein``, ``lower_cost``) and ``reuse_existing`` (``on``); the level
chips ``level-calorie``, ``level-protein`` and ``level-cost`` inside a slot or suggestion element.
"""

import re
from collections.abc import Iterable
from html.parser import HTMLParser
from typing import Any

from tests.acceptance.helpers import kind, page, recipe_id, slots

LOWER_CALORIE = "lower_calorie"
HIGHER_PROTEIN = "higher_protein"
LOWER_COST = "lower_cost"
ALL_PREFERENCES = (LOWER_CALORIE, HIGHER_PROTEIN, LOWER_COST)

# Nutrition figures, as Mealie holds them, that give each level (PRD N1).
LOW_CAL, MEDIUM_CAL, HIGH_CAL = "350 kcal", "500 kcal", "800 kcal"
HIGH_PROTEIN, MEDIUM_PROTEIN, LOW_PROTEIN = "32 g", "15 g", "5 g"

_HOLDER = re.compile(r"^(slot-\d{4}-\d{2}-\d{2}-[a-z]+|suggestion-\d+)$")
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"}


class _Chips(HTMLParser):
    """Collects the ``level-*`` chips inside each slot and suggestion element."""

    def __init__(self) -> None:
        super().__init__()
        self.found: dict[str, dict[str, str]] = {}
        self._stack: list[tuple[str, str]] = []
        self._chip: tuple[str, str, int] | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID:
            return
        testid = dict(attrs).get("data-testid") or ""
        if _HOLDER.match(testid):
            self.found.setdefault(testid, {})
        holder = next((t for _, t in reversed(self._stack) if _HOLDER.match(t)), None)
        self._stack.append((tag, testid))
        if testid.startswith("level-") and holder is not None:
            self._chip = (holder, testid.removeprefix("level-"), len(self._stack))
            self._text = []

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index][0] != tag:
                continue
            if self._chip is not None and index < self._chip[2]:
                holder, measure, _ = self._chip
                self.found[holder][measure] = " ".join("".join(self._text).split())
                self._chip = None
            del self._stack[index:]
            return

    def handle_data(self, data: str) -> None:
        if self._chip is not None:
            self._text.append(data)


def chips(response: Any) -> dict[str, dict[str, str]]:
    """Slot or suggestion testid -> measure ("calorie", "protein", "cost") -> chip text."""
    parser = _Chips()
    parser.feed(response.text)
    parser.close()
    return parser.found


def slot_chips(response: Any, day: str = "2026-12-01", meal: str = "dinner") -> dict[str, str]:
    return chips(response)[f"slot-{day}-{meal}"]


def plan_data(
    *,
    preferences: Iterable[str] = (),
    reuse_existing: bool = False,
    start: str = "2026-12-01",
    days: int = 1,
    people: int = 2,
    meals: Iterable[str] = ("dinner",),
    leftovers: str = "none",
    seed: int = 1,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "start": start,
        "days": str(days),
        "people": str(people),
        "meals": list(meals),
        "leftovers": leftovers,
        "seed": str(seed),
    }
    ticked = list(preferences)
    if ticked:
        data["preferences"] = ticked
    if reuse_existing:
        data["reuse_existing"] = "on"
    return data


def make_plan(client: Any, **fields: Any) -> Any:
    """Make plan without JavaScript; the response is the plan page."""
    return client.post("/plans", data=plan_data(**fields))


def planned(fake_mealie: Any, response: Any) -> list[str]:
    """The names of the cooked recipes, one per recipe slot, sorted."""
    names = {recipe.id: recipe.name for recipe in fake_mealie.recipes}
    return sorted(
        names[recipe_id(element)]
        for element in slots(page(response)).values()
        if kind(element) == "recipe"
    )


def preference_library(fake_mealie: Any) -> dict[str, Any]:
    """The example library of PRD C2, with its levels given by nutrition figures."""
    rows = (
        ("Chicken salad", ["chicken", "lettuce", "tomato"], LOW_CAL, HIGH_PROTEIN),
        ("Chicken wrap", ["chicken", "lettuce", "tortilla"], MEDIUM_CAL, HIGH_PROTEIN),
        ("Cheese toastie", ["bread", "cheese", "ham"], HIGH_CAL, MEDIUM_PROTEIN),
        ("Lentil soup", ["lentils", "carrot", "onion"], LOW_CAL, MEDIUM_PROTEIN),
    )
    return {
        name: fake_mealie.add_recipe(name, ingredients, calories=calories, protein=protein)
        for name, ingredients, calories, protein in rows
    }


def swap_url(response: Any, day: str = "2026-12-01", meal: str = "dinner") -> str:
    """The slot's options URL; the swap URL is the same path ending in ``/swap``."""
    return str(page(response).one(f"swap-{day}-{meal}").get("href"))


def swap_to(client: Any, response: Any, recipe: Any, day: str, meal: str) -> Any:
    url = swap_url(response, day, meal).removesuffix("/options") + "/swap"
    return client.post(url, data={"recipe_id": recipe.id})
