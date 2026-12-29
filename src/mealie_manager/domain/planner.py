"""Fill plan slots with the most weighted ingredient reuse (F04, C5). Pure."""

import random
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from mealie_manager.domain.ingredients import IngredientLabel, resolve, staple_set
from mealie_manager.domain.models import LeftoverMode, Meal, Recipe, SlotKind
from mealie_manager.domain.pointsbound import PointsBound
from mealie_manager.domain.reuse import name_weights
from mealie_manager.domain.slots import Slot, leftover_target
from mealie_manager.domain.variety import blocked_days, is_allowed

MAX_NODES = 200_000
MAX_SECONDS = 5.0
LEFTOVER_MARK = -2


@dataclass(frozen=True, slots=True)
class PlannedSlot:
    slot: Slot
    recipe: Recipe | None  # None = empty slot
    kind: SlotKind = SlotKind.RECIPE
    leftover_of: Slot | None = None  # the cooked slot a leftover slot comes from


def leftover_portions(servings: int | None, people: int) -> int:
    """Portions left after cooking for ``people``; missing or 0 servings means ``people`` (F05)."""
    return (servings or people) - people


def serving_note(servings: int | None, people: int) -> str | None:
    """The note for a recipe serving fewer than the people eating, else None (F05)."""
    if servings is not None and 0 < servings < people:
        return f"serves {servings}, cooking for {people}"
    return None


def _target_indices(slots: Sequence[Slot], leftovers: LeftoverMode) -> list[int]:
    """Per slot, the index of the slot its leftovers go to; -1 when there is none."""
    position = {(slot.date, slot.meal): i for i, slot in enumerate(slots)}
    targets: list[int] = []
    for slot in slots:
        target = leftover_target(slot.date, slot.meal, leftovers)
        targets.append(-1 if target is None else position.get(target, -1))
    return targets


@dataclass(frozen=True, slots=True)
class PlanOutcome:
    slots: tuple[PlannedSlot, ...]  # same order as the input slots
    empties: int
    reuse: int  # weighted reuse over the counted and cooked recipes
    exhaustive: bool  # False when a budget stopped the search
    nodes: int
    avoided: int = 0  # cooked slots that used an avoided recipe
    points: int = 0  # preference points over the cooked slots


@dataclass(frozen=True, slots=True)
class _Library:
    """Per recipe (in planner order): resolved name ids, their total weight, last cook, fits.

    A total sums the library-wide weights of the recipe's names, the same weights the score uses,
    so the search bound is never below what the recipe can add (ADR-019).
    """

    names: list[tuple[int, ...]]
    totals: list[int]
    weight: list[int]  # per name id
    last_cook: list[date | None]
    has_leftover: list[bool]
    fits: list[frozenset[Meal]]
    avoided: list[bool]  # recipe is in the avoid set
    points: list[int]  # preference points per cook
    counted: list[int]  # recipe index of each meal already in Mealie (ADR-032)
    blocked: list[frozenset[date]]  # per recipe, slot dates its counted meals rule out


class _Search:
    """Depth-first branch and bound over slots; state is mutated and undone in place."""

    def __init__(
        self,
        library: _Library,
        slot_dates: list[date],
        slot_meals: list[Meal],
        target_of: list[int],
        no_repeat_days: int,
        rng: random.Random,
        monotonic: Callable[[], float],
        max_nodes: int,
        max_seconds: float,
    ) -> None:
        self.lib = library
        self.slot_meals = slot_meals
        self.target_of = target_of
        self.source = [-1] * len(slot_dates)
        self.best_source: list[int] = []
        self.slot_dates = slot_dates
        self.slot_count = len(slot_dates)
        self.no_repeat_days = no_repeat_days
        self.rng = rng
        self.monotonic = monotonic
        self.max_nodes = max_nodes
        self.max_seconds = max_seconds
        self.started = monotonic()
        self.nodes = 0
        self.stopped = False
        self.counts = [0] * len(library.weight)
        self.reuse = 0
        self.avoided = 0
        self.points = 0
        # Built only when points can be earned, so a plan without preferences does no extra work.
        self.bound = (
            PointsBound(
                library.points,
                library.fits,
                library.last_cook,
                slot_dates,
                slot_meals,
                no_repeat_days,
                targets=target_of,
                claimers=library.has_leftover,
                blocked=library.blocked,
            )
            if any(library.points)
            else None
        )
        self.current = [-1] * self.slot_count
        self.best: tuple[int, int, int, int] | None = None  # (empties, avoided, points, reuse)
        self.best_assignment: list[int] = []
        best_total: dict[Meal, int] = {
            meal: max(
                (t for t, fit in zip(library.totals, library.fits, strict=True) if meal in fit),
                default=0,
            )
            for meal in set(slot_meals)
        }
        self.slot_bound = [best_total[meal] for meal in slot_meals]
        self.suffix = [0] * (self.slot_count + 1)
        for d in range(self.slot_count - 1, -1, -1):
            self.suffix[d] = self.suffix[d + 1] + self.slot_bound[d]
        self.claimed_bound = 0  # bound of the leftover slots ahead that a cook has claimed
        for index in library.counted:  # meals already in Mealie: reused from, never cooked
            self.reuse += self._gain(index)
            for name in library.names[index]:
                self.counts[name] += 1

    def _over_budget(self) -> bool:
        if self.best is None:  # the first dive is always completed
            return False
        return self.nodes >= self.max_nodes or self.monotonic() - self.started >= self.max_seconds

    def _not_better(self, empties: int, avoided: int, points_bound: int, reuse_bound: int) -> bool:
        """True when nothing with these counts and at most these bounds can beat the best.

        Empties and avoided slots only grow along a branch, so they prune first; then points,
        then reuse.
        """
        if self.best is None:
            return False
        best_empties, best_avoided, best_points, best_reuse = self.best
        if (empties, avoided) != (best_empties, best_avoided):
            return (empties, avoided) > (best_empties, best_avoided)
        if points_bound != best_points:
            return points_bound < best_points
        return reuse_bound <= best_reuse

    def _points_upper(self, depth: int) -> int:
        """Most preference points the slots from ``depth`` on can still add."""
        return 0 if self.bound is None else self.bound.upper(depth)

    def _claim_target(self, depth: int) -> int:
        """The slot a cook at ``depth`` can claim when points can be earned, else -1."""
        target = self.target_of[depth]
        if self.bound is None or target < 0 or self.source[target] >= 0:
            return -1
        return target

    def _points_ahead(self, depth: int, target: int) -> tuple[int, int]:
        """The points bound after ``depth``, without and with ``target`` claimed."""
        plain = self._points_upper(depth + 1)
        if self.bound is None or target < 0:
            return plain, plain
        self.bound.claim(target)
        claimed = self.bound.upper(depth + 1)
        self.bound.unclaim(target)
        return plain, claimed

    def _outlook(self, depth: int, target: int) -> tuple[bool, int]:
        """Whether to claim ``target`` before it is wasted, and the points it could earn."""
        if self.bound is None or target < 0:
            return False, 0
        return self.bound.target_outlook(depth, target)

    def _order(
        self, index: int, claims: bool, outlook: tuple[bool, int], gain: int
    ) -> tuple[bool, bool, int, bool, int]:
        """Sort key: claims a slot at risk, avoidance, points (doubled), non-claiming, reuse gain.

        A cook that claims a leftover is charged the points the claimed slot could otherwise earn,
        at most its own.
        """
        claim_now, earnable = outlook
        points = self.lib.points[index]
        value = 2 * points - (min(points, earnable) if claims else 0)
        return not (claims and claim_now), self.lib.avoided[index], -value, claims, -gain

    def _gain(self, index: int) -> int:
        counts = self.counts
        weight = self.lib.weight
        return sum(weight[n] for n in self.lib.names[index] if counts[n] >= 1)

    def _upper(self, depth: int) -> int:
        """Most reuse the slots from ``depth`` on can still add."""
        return self.suffix[depth] - self.claimed_bound

    def run(self, depth: int, empties: int) -> None:
        if depth == self.slot_count:
            if self.best is None or (-empties, -self.avoided, self.points, self.reuse) > (
                -self.best[0],
                -self.best[1],
                self.best[2],
                self.best[3],
            ):
                self.best = (empties, self.avoided, self.points, self.reuse)
                self.best_assignment = list(self.current)
                self.best_source = list(self.source)
            return
        if self.source[depth] >= 0:  # leftovers: add nothing and are not a cook
            self.current[depth] = LEFTOVER_MARK
            self.claimed_bound -= self.slot_bound[depth]
            if self.bound is not None:
                self.bound.unclaim(depth)
            self.run(depth + 1, empties)
            self.claimed_bound += self.slot_bound[depth]
            if self.bound is not None:
                self.bound.claim(depth)
            return
        day = self.slot_dates[depth]
        n = self.no_repeat_days
        meal = self.slot_meals[depth]
        lib = self.lib
        free = [
            i
            for i in range(len(lib.names))
            if meal in lib.fits[i]
            and day not in lib.blocked[i]
            and is_allowed(lib.last_cook[i], day, n)
        ]
        if not free:
            self._step(depth, empties + 1, -1)
            return
        self.rng.shuffle(free)
        gains = {i: self._gain(i) for i in free}
        avoided_flags = lib.avoided
        target = self._claim_target(depth)
        claims = {i: target >= 0 and lib.has_leftover[i] for i in free}
        outlook = self._outlook(depth, target)
        free.sort(key=lambda i: self._order(i, claims[i], outlook, gains[i]))
        ahead = self._upper(depth + 1)
        points_ahead = self._points_ahead(depth, target)
        for index in free:
            # Sorted by _order; a later candidate may still be better: no break.
            if self._not_better(
                empties,
                self.avoided + avoided_flags[index],
                self.points + lib.points[index] + points_ahead[claims[index]],
                self.reuse + gains[index] + ahead,
            ):
                continue
            self._step(depth, empties, index)
            if self.stopped:
                return

    def _step(self, depth: int, empties: int, index: int) -> None:
        if self._over_budget():
            self.stopped = True
            return
        self.nodes += 1
        lib = self.lib
        previous: date | None = None
        claimed = -1
        gain = 0
        used_avoided = index >= 0 and lib.avoided[index]
        if used_avoided:
            self.avoided += 1
        if index >= 0:
            previous = lib.last_cook[index]
            lib.last_cook[index] = self.slot_dates[depth]
            gain = self._gain(index)
            self.reuse += gain
            for name in lib.names[index]:
                self.counts[name] += 1
            self.points += lib.points[index]
            if self.bound is not None:
                self.bound.use(index)
            target = self.target_of[depth]
            if lib.has_leftover[index] and target >= 0 and self.source[target] < 0:
                self.source[target] = depth
                claimed = target
                self.claimed_bound += self.slot_bound[target]
                if self.bound is not None:
                    self.bound.claim(target)
        self.current[depth] = index
        if not self._not_better(
            empties,
            self.avoided,
            self.points + self._points_upper(depth + 1),
            self.reuse + self._upper(depth + 1),
        ):
            self.run(depth + 1, empties)
        if claimed >= 0:
            self.source[claimed] = -1
            self.claimed_bound -= self.slot_bound[claimed]
            if self.bound is not None:
                self.bound.unclaim(claimed)
        if index >= 0:
            self.points -= lib.points[index]
            if self.bound is not None:
                self.bound.release(index)
            for name in lib.names[index]:
                self.counts[name] -= 1
            self.reuse -= gain
            lib.last_cook[index] = previous
        if used_avoided:
            self.avoided -= 1


def _planned(
    slots: Sequence[Slot],
    ordered: Sequence[Recipe],
    assignment: Sequence[int],
    source: Sequence[int],
    i: int,
) -> PlannedSlot:
    if assignment[i] == LEFTOVER_MARK:
        origin = source[i]
        return PlannedSlot(slots[i], ordered[assignment[origin]], SlotKind.LEFTOVER, slots[origin])
    if assignment[i] < 0:
        return PlannedSlot(slots[i], None, SlotKind.EMPTY)
    return PlannedSlot(slots[i], ordered[assignment[i]])


def _library(
    ordered: Sequence[Recipe],
    staples: frozenset[str],
    labels: Mapping[str, IngredientLabel],
    history: Mapping[str, date],
    people: int,
    meal_fit: Mapping[str, frozenset[Meal]],
    avoid: frozenset[str] = frozenset(),
    points: Mapping[str, int] | None = None,
    counted: Sequence[tuple[str, date]] = (),
    slot_dates: Sequence[date] = (),
    no_repeat_days: int = 0,
) -> _Library:
    index_of = {recipe.id: i for i, recipe in enumerate(ordered)}
    cooks: list[list[date]] = [[] for _ in ordered]
    known = [(index_of[recipe_id], day) for recipe_id, day in counted if recipe_id in index_of]
    for index, day in known:
        cooks[index].append(day)
    resolved = [resolve(sorted(recipe.ingredient_keys), labels, staples) for recipe in ordered]
    weights = name_weights(resolved)
    ids = {name: i for i, name in enumerate(weights)}
    every_meal = frozenset(Meal)
    return _Library(
        names=[tuple(ids[name] for name in recipe) for recipe in resolved],
        totals=[sum(weights[name] for name in recipe) for recipe in resolved],
        weight=list(weights.values()),
        last_cook=[history.get(recipe.id) for recipe in ordered],
        has_leftover=[leftover_portions(r.servings, people) >= people for r in ordered],
        fits=[meal_fit.get(recipe.id, every_meal) for recipe in ordered],
        avoided=[recipe.id in avoid for recipe in ordered],
        points=[(points or {}).get(recipe.id, 0) for recipe in ordered],
        counted=[index for index, _ in known],
        blocked=[blocked_days(days, slot_dates, no_repeat_days) for days in cooks],
    )


def plan_meals(
    recipes: Sequence[Recipe],
    slots: Sequence[Slot],
    staples: Collection[str],
    seed: int,
    *,
    no_repeat_days: int = 0,
    last_cooked: Mapping[str, date] | None = None,
    monotonic: Callable[[], float] = time.monotonic,
    max_nodes: int = MAX_NODES,
    max_seconds: float = MAX_SECONDS,
    people: int = 1,
    leftovers: LeftoverMode = LeftoverMode.NONE,
    meal_fit: Mapping[str, frozenset[Meal]] | None = None,
    labels: Mapping[str, IngredientLabel] | None = None,
    avoid_recipe_ids: Collection[str] = frozenset(),
    points: Mapping[str, int] | None = None,
    counted: Sequence[tuple[str, date]] = (),
) -> PlanOutcome:
    """Fill ``slots`` for fewest empties, fewest avoided, most points, then most reuse (F04, F76).

    ``points`` (recipe id -> preference points per cook; missing is 0) rank above reuse but never
    leave a slot empty. With none, or all zero, the plan for a seed is the same as without them.

    ``avoid_recipe_ids`` are recipes to use only where nothing else fits (Regenerate, C6): a
    plan with fewer cooked slots from that set beats one with more reuse, but never one with
    fewer empty slots.

    Ingredients are compared by resolved name (``labels`` gives canonical names and perishables,
    which weigh 2); with no labels the keys are the names. Reuse is ``reuse_score`` over the
    counted and cooked recipes; the seeded order breaks ties.

    ``counted`` are meals already in Mealie as (recipe id, date) pairs, one per meal (F82); ids
    not in ``recipes`` are ignored. They never fill a slot or earn points, and with
    ``no_repeat_days`` above 0 their recipe is not cooked within that many days of their date.

    ``meal_fit`` (recipe id -> meals it suits) limits a cooked slot to recipes that suit its
    meal; a missing id or no mapping means every meal. Leftover slots ignore it.

    A recipe may fill a slot only when the no-repeat window allows it, counting
    ``last_cooked`` (recipe id -> last date from Mealie) and earlier slots of this plan.
    A cooked recipe serving at least twice ``people`` gives its target slot leftovers.
    ``staples`` may be raw names or already normalised; both give the same outcome.
    """
    ordered = sorted(recipes, key=lambda recipe: recipe.id)
    library = _library(
        ordered,
        staple_set(staples),
        labels or {},
        last_cooked or {},
        people,
        meal_fit or {},
        frozenset(avoid_recipe_ids),
        points,
        counted,
        [slot.date for slot in slots],
        no_repeat_days,
    )
    rng = random.Random(seed)  # noqa: S311 - seeded tie-breaking, not security
    search = _Search(
        library,
        [slot.date for slot in slots],
        [slot.meal for slot in slots],
        _target_indices(slots, leftovers),
        no_repeat_days,
        rng,
        monotonic,
        max_nodes,
        max_seconds,
    )
    search.run(0, 0)
    planned = tuple(
        _planned(slots, ordered, search.best_assignment, search.best_source, i)
        for i in range(len(slots))
    )
    empties, avoided, earned, reuse = search.best if search.best is not None else (0, 0, 0, 0)
    return PlanOutcome(planned, empties, reuse, not search.stopped, search.nodes, avoided, earned)
