"""Plan figures: ingredients to buy, shared ingredients, leftovers (F14, F15). Pure."""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass

from mealie_manager.domain.edits import SlotKey, SlotState
from mealie_manager.domain.ingredients import staple_set
from mealie_manager.domain.levels import LevelSource, Preference, RecipeLevels, wanted_level
from mealie_manager.domain.models import Placement, SlotKind
from mealie_manager.domain.suggestions import union_keys

_MINUS = chr(0x2212)
_MEASURES = {
    Preference.LOWER_CALORIE: "calorie",
    Preference.HIGHER_PROTEIN: "protein",
    Preference.LOWER_COST: "cost",
}


@dataclass(frozen=True, slots=True)
class LevelChip:
    """One level of a planned recipe, in words."""

    measure: str
    text: str


@dataclass(frozen=True, slots=True)
class PreferenceFigure:
    """``matching`` of ``cooked`` meals are at the level a preference wants."""

    preference: Preference
    matching: int
    cooked: int
    words: str


@dataclass(frozen=True, slots=True)
class PlanInsights:
    """Derived plan figures; ``shared_counts`` is sorted by key, only planned keys used 2+ times
    across planned and counted meals."""

    to_buy: int = 0
    shared_counts: tuple[tuple[str, int], ...] = ()
    leftovers: int = 0

    @property
    def shared(self) -> frozenset[str]:
        return frozenset(key for key, _ in self.shared_counts)

    def count_for(self, key: str) -> int:
        """How many planned and counted meals use ``key`` (0 when it is not shared)."""
        return dict(self.shared_counts).get(key, 0)


def plan_insights(
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: Collection[str],
    counted: Sequence[str] = (),
) -> PlanInsights:
    """Count distinct, shared and leftover figures for a plan (F14, F15, F82).

    ``recipe_keys`` holds each recipe's resolved ingredient names (C5). ``counted`` is one recipe
    id per meal already in Mealie, repeats kept: it adds uses of planned names only, never a name
    to buy.
    """
    ignore = staple_set(staples)
    counts: Counter[str] = Counter()
    leftovers = 0
    for slot in slots:
        if slot.kind is SlotKind.LEFTOVER:
            leftovers += 1
        elif slot.kind is SlotKind.RECIPE and slot.recipe_id is not None:
            counts.update(set(recipe_keys.get(slot.recipe_id, ())) - ignore)
    for recipe_id in counted:
        # Staples were never counted above, so the intersection drops them too.
        counts.update(set(recipe_keys.get(recipe_id, ())) & counts.keys())
    shared = tuple(sorted((key, n) for key, n in counts.items() if n >= 2))
    return PlanInsights(len(counts), shared, leftovers)


def level_chips(levels: RecipeLevels, preferences: Collection[Preference]) -> tuple[LevelChip, ...]:
    """A chip for each chosen preference whose level is known, in fixed order (F78)."""
    chips: list[LevelChip] = []
    for preference in Preference:
        if preference not in preferences:
            continue
        measure, _ = wanted_level(levels, preference)
        if measure is None:
            continue
        name = _MEASURES[preference]
        estimate = " (est.)" if measure.source is LevelSource.AI else ""
        text = f"{measure.level.value.capitalize()} {name}{estimate}"
        chips.append(LevelChip(name, text))
    return tuple(chips)


def preference_figures(
    slots: Sequence[SlotState],
    recipe_levels: Mapping[str, RecipeLevels],
    preferences: Collection[Preference],
) -> tuple[PreferenceFigure, ...]:
    """For each chosen preference, how many cooked meals are at the wanted level (F78)."""
    cooked = [
        recipe_levels.get(slot.recipe_id, RecipeLevels())
        for slot in slots
        if slot.kind is SlotKind.RECIPE and slot.recipe_id is not None
    ]
    figures: list[PreferenceFigure] = []
    for preference in Preference:
        if preference not in preferences:
            continue
        _, best = wanted_level(RecipeLevels(), preference)
        measures = (wanted_level(levels, preference)[0] for levels in cooked)
        matching = sum(measure is not None and measure.level is best for measure in measures)
        words = f"{best.value} {_MEASURES[preference]}"
        figures.append(PreferenceFigure(preference, matching, len(cooked), words))
    return tuple(figures)


def suggestion_saving(
    slots: Sequence[SlotState],
    recipe_keys: Mapping[str, Collection[str]],
    staples: Collection[str],
    suggestion_keys: Collection[str],
    placement: Placement,
    target: SlotKey | None,
) -> int:
    """Change in ingredients to buy if the suggestion took its placement (F06).

    ``recipe_keys`` and ``suggestion_keys`` hold resolved ingredient names (C5).
    """
    if placement is Placement.NONE or target is None:
        return 0
    ignore = staple_set(staples)
    cooked = [slot for slot in slots if slot.kind is SlotKind.RECIPE]
    current = len(union_keys(cooked, recipe_keys, ignore))
    if placement is Placement.SWAP:
        cooked = [slot for slot in cooked if slot.key != target]
    new = union_keys(cooked, recipe_keys, ignore) | (frozenset(suggestion_keys) - ignore)
    return len(new) - current


def format_saving(delta: int) -> str:
    """Words for a change in the shopping list (F06)."""
    if delta == 0:
        return "no change to the shopping list"
    noun = "ingredient" if abs(delta) == 1 else "ingredients"
    sign = "+" if delta > 0 else _MINUS
    return f"{sign}{abs(delta)} {noun} to buy"
