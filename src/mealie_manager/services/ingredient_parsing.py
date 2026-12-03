"""Have Mealie parse an imported recipe's ingredient lines and save them back (F53, ADR-021).

It takes only the Mealie client, so it never touches the database. A failure is reported in the
outcome and never raised: the import stands with its lines unchanged.
"""

import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from mealie_manager.clients.mealie import MealieClient, MealieError
from mealie_manager.domain.models import IngredientUpdate, NamedRef, RecipeDetail

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ParseOutcome:
    """The recipe detail to cache, and whether parsing failed."""

    detail: RecipeDetail
    failed: bool


class _Names:
    """Foods or units by name, ignoring case: listed at most once, each created at most once."""

    def __init__(
        self,
        list_all: Callable[[], Iterable[NamedRef]],
        create: Callable[[str], NamedRef],
    ) -> None:
        self._list_all = list_all
        self._create = create
        self._known: dict[str, NamedRef] | None = None

    def resolve(self, ref: NamedRef) -> NamedRef:
        """``ref`` with an id: its own, Mealie's for the same name, or a newly created one."""
        if ref.id is not None:
            return ref
        if self._known is None:
            self._known = {}
            for found in self._list_all():
                self._known.setdefault(_key(found.name), found)
        key = _key(ref.name)
        if key not in self._known:
            self._known[key] = self._create(ref.name.strip())
        return self._known[key]


def _key(name: str) -> str:
    return name.strip().casefold()


def parse_imported(client: MealieClient, detail: RecipeDetail) -> ParseOutcome:
    """Parse the lines that have text and no food, save them and read the recipe again (F53)."""
    targets = [
        (index, line.text)
        for index, line in enumerate(detail.ingredients)
        if line.food_name is None and line.text.strip()
    ]
    if not targets:
        return ParseOutcome(detail, False)
    try:
        client.save_parsed_ingredients(detail.slug, _updates(client, targets))
    except MealieError as exc:
        logger.warning("Ingredient parsing failed: error=%s", type(exc).__name__)
        return ParseOutcome(detail, True)
    try:
        return ParseOutcome(client.get_recipe(detail.slug), False)
    except MealieError as exc:
        logger.warning("Reading the parsed recipe failed: error=%s", type(exc).__name__)
        return ParseOutcome(detail, False)


def _updates(client: MealieClient, targets: list[tuple[int, str]]) -> list[IngredientUpdate]:
    """The parse of every target line, with its food and unit resolved to Mealie's.

    A line with no food resolves nothing, so no unit is created that no line would use.
    """
    results = client.parse_ingredients([text for _, text in targets])
    foods = _Names(client.list_foods, client.create_food)
    units = _Names(client.list_units, client.create_unit)
    updates: list[IngredientUpdate] = []
    for (index, text), parsed in zip(targets, results, strict=True):
        if parsed.food is not None:
            unit = None if parsed.unit is None else units.resolve(parsed.unit)
            parsed = replace(parsed, food=foods.resolve(parsed.food), unit=unit)
        updates.append(IngredientUpdate(index, text, parsed))
    return updates
