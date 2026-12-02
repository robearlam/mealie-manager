"""Shared helpers for the acceptance tests. They drive the app through HTTP routes only.

HTML is read with a small stdlib parser (``Page``) so the acceptance tests need no extra
dependency. Tests select elements by ``data-testid`` only, as the testing standard says.

Contract that the foundation task (T001) and the feature tasks must honour:

Fixtures (tests/conftest.py)
- ``client``: ``TestClient`` on a fresh app, no password set yet.
- ``authed_client``: admin password set (``PASSWORD``) and logged in, Mealie NOT connected.
- ``logged_in_client``: ``authed_client`` plus Mealie connection saved against ``fake_mealie``.
- ``fake_mealie``: ``FakeMealie`` with ``base_url`` ("https://mealie.example.com"),
  ``api_key``, ``version``,
  ``add_recipe(name, ingredients, servings=None, org_url=None)`` returning an object with
  ``.id`` and ``.name``,
  ``add_mealplan(day, recipe=None, title=None, entry_type="dinner")``,
  ``recipes`` (list, each with ``.id``, ``.name``, ``.org_url``),
  ``mealplans`` (list with ``.date``, ``.entry_type``, ``.title``, ``.recipe_id``),
  ``shopping_lists`` (list with ``.name`` and ``.recipe_ids``, the recipes added through
  add-recipe-to-list),
  ``requests`` (every ``httpx.Request`` received),
  ``writes`` (the subset of ``requests`` that mutate Mealie, excluding the read-only
  test-scrape endpoint),
  ``pages`` (url -> ScrapeResult; an unknown URL fails to scrape the way Mealie does), and
  ``fail_mealplan_on(day, meal)`` making that entry's create call return 500.
  Any host other than ``base_url`` raises ``httpx.ConnectError``; a wrong API key gives 401.
- ``fake_finder``: ``FakeUrlFinder`` with ``urls`` (list), ``reply_text``, ``calls`` (each
  with ``.provider``, ``.model``, ``.excluded_domains``), ``rejected_keys`` (set of API
  keys the fake provider rejects), ``models`` (the key's ``ModelInfo`` list; None is a small
  per-provider default: ``m1`` then ``m2`` for Anthropic, none with a family marker)
  and ``missing_models`` / ``rejected_models`` (model ids that searches and classification
  fail on, like a provider's 404 or 400).
- ``clock``: ``FixedClock`` at 2026-11-30 (a Monday).

Routes and form fields are those of factory/standards/design-standard.md. Field names fixed
here: setup form ``password`` + ``password_confirm``; login form ``password``; Mealie
settings form ``base_url`` + ``api_key``; provider form ``api_key`` and an optional ``model``
chosen from the key's list (at most one provider is linked); plan form ``start`` (ISO date),
``days``, ``people``, ``meals`` (repeated), ``leftovers``, ``seed``.
A suggestion element carries ``data-status`` ("pending", "approved" or "denied") and
``data-placement`` (``<YYYY-MM-DD>-<meal>`` of the slot it would fill, the slot testid without
its ``slot-`` prefix). Slot elements contain the recipe name or "Leftovers: <name>" as text.
``fake_mealie.add_recipe`` may be called with ``servings=None``.
The plan form re-renders on change with ``GET /?meals=dinner&...`` (the HTMX ``hx-get``).
"""

from __future__ import annotations

import importlib
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from typing import Any

PASSWORD = "correct horse battery staple"
NO_RECIPE = "No recipe — find more or leave empty"

_SLOT_ID = re.compile(r"^slot-(\d{4}-\d{2}-\d{2})-(breakfast|lunch|dinner)$")
_SUGGESTION_ID = re.compile(r"^suggestion-(\d+)$")
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source"}


@dataclass
class Element:
    tag: str
    attrs: dict[str, str | None]
    parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())

    def get(self, name: str) -> str:
        value = self.attrs.get(name)
        assert value is not None, f"<{self.tag}> has no attribute {name!r}"
        return value

    @property
    def testid(self) -> str:
        return self.attrs.get("data-testid") or ""

    @property
    def disabled(self) -> bool:
        return "disabled" in self.attrs


class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.elements: list[Element] = []
        self._stack: list[Element] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        element = Element(tag, dict(attrs))
        self.elements.append(element)
        if tag not in _VOID:
            self._stack.append(element)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.elements.append(Element(tag, dict(attrs)))

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                return

    def handle_data(self, data: str) -> None:
        for element in self._stack:
            element.parts.append(data)


class Page:
    def __init__(self, html: str) -> None:
        collector = _Collector()
        collector.feed(html)
        collector.close()
        self.elements = collector.elements
        self.html = html

    def all(self, name: str) -> list[Element]:
        return [element for element in self.elements if element.testid == name]

    def one(self, name: str) -> Element:
        found = self.all(name)
        assert found, f"no element with data-testid={name!r}"
        return found[0]

    def has(self, name: str) -> bool:
        return bool(self.all(name))

    def text(self, name: str) -> str:
        return self.one(name).text

    def matching(self, pattern: re.Pattern[str]) -> list[Element]:
        return [element for element in self.elements if pattern.match(element.testid)]

    def named(self, tag: str, name: str) -> list[Element]:
        return [e for e in self.elements if e.tag == tag and e.attrs.get("name") == name]


def page(response: Any) -> Page:
    return Page(response.text)


def set_password(client: Any, password: str = PASSWORD) -> Any:
    return client.post("/setup", data={"password": password, "password_confirm": password})


def login(client: Any, password: str = PASSWORD) -> Any:
    return client.post("/login", data={"password": password})


def set_planning(
    client: Any,
    *,
    no_repeat_days: int | str = 14,
    suggestion_count: int | str = 3,
    staples: str = "salt\npepper\nblack pepper\nolive oil\nvegetable oil\nwater",
) -> Any:
    return client.post(
        "/settings/planning",
        data={
            "no_repeat_days": str(no_repeat_days),
            "suggestion_count": str(suggestion_count),
            "staples": staples,
        },
    )


def post_plan(
    client: Any,
    *,
    start: str = "2026-12-01",
    days: int = 1,
    people: int = 2,
    meals: Iterable[str] = ("dinner",),
    leftovers: str = "none",
    seed: int = 1,
) -> Any:
    data: dict[str, Any] = {
        "start": start,
        "days": str(days),
        "people": str(people),
        "leftovers": leftovers,
        "seed": str(seed),
    }
    chosen = list(meals)
    if chosen:
        data["meals"] = chosen
    return client.post("/plans", data=data)


def plan_id(response: Any) -> int:
    return int(str(response.url).rstrip("/").rsplit("/", 1)[-1])


def slots(doc: Page) -> dict[tuple[date, str], Element]:
    found: dict[tuple[date, str], Element] = {}
    for element in doc.matching(_SLOT_ID):
        match = _SLOT_ID.match(element.testid)
        assert match is not None
        found[(date.fromisoformat(match.group(1)), match.group(2))] = element
    return found


def slot(doc: Page, day: str, meal: str = "dinner") -> Element:
    element = slots(doc).get((date.fromisoformat(day), meal))
    assert element is not None, f"no slot {day} {meal}"
    return element


def kind(element: Element) -> str:
    return element.get("data-kind")


def recipe_id(element: Element) -> str:
    return element.get("data-recipe-id")


def suggestions(doc: Page) -> list[Element]:
    return doc.matching(_SUGGESTION_ID)


def suggestion_id(element: Element) -> int:
    match = _SUGGESTION_ID.match(element.testid)
    assert match is not None
    return int(match.group(1))


def add_page(
    fake_mealie: Any,
    url: str,
    name: str,
    ingredients: list[str],
    servings: int = 4,
) -> None:
    """Register a page that Mealie's scraper can parse into a recipe."""
    scrape_result = importlib.import_module("tests.fakes.fake_mealie").ScrapeResult

    fake_mealie.pages[url] = scrape_result(
        name=name, ingredients=ingredients, servings=servings, url=url
    )


def link_provider(client: Any, provider: str = "anthropic", api_key: str = "sk-test-1234") -> None:
    """Link the one AI provider the way the form does: Check key, then Save with the model the
    check selected (none when the check failed)."""
    checked = page(check_key(client, provider, api_key))
    options = [o for o in model_options(checked) if "selected" in o.attrs]
    model = options[0].get("value") if options else None
    link_with_model(client, provider, model, api_key)


def model_info(model_id: str, created: int | None = None, generates_content: bool = True) -> Any:
    """A ``ModelInfo`` (domain/models.py) for ``fake_finder.models``, imported lazily so the
    pending acceptance files collect before the delivering task adds the type (ADR-014)."""
    models = importlib.import_module("mealie_manager.domain.models")
    return models.ModelInfo(id=model_id, created=created, generates_content=generates_content)


def check_key(client: Any, provider: str = "anthropic", api_key: str = "sk-test-1234") -> Any:
    """Press "Check key" the way the HTMX form does."""
    return client.post(
        f"/settings/providers/{provider}/test",
        data={"api_key": api_key},
        headers={"HX-Request": "true"},
    )


def link_with_model(
    client: Any, provider: str, model: str | None, api_key: str = "sk-test-1234"
) -> Any:
    """Save a provider with a chosen model (what Save sends after a successful check)."""
    data = {"api_key": api_key}
    if model is not None:
        data["model"] = model
    return client.post(f"/settings/providers/{provider}", data=data)


def model_options(doc: Page) -> list[Element]:
    """The ``<option>`` elements of the ``provider-model-select`` dropdown, in order."""
    found: list[Element] = []
    inside = False
    for element in doc.elements:
        if element.tag == "select":
            inside = element.testid == "provider-model-select"
        elif element.tag == "option" and inside:
            found.append(element)
    return found


def selected_model(doc: Page) -> str:
    chosen = [option for option in model_options(doc) if "selected" in option.attrs]
    assert len(chosen) == 1, "exactly one model must be selected"
    return chosen[0].get("value")


def requests_mentioning(fake_mealie: Any, needle: str) -> list[Any]:
    return [
        request
        for request in fake_mealie.requests
        if needle in str(request.url) or needle.encode() in request.content
    ]
