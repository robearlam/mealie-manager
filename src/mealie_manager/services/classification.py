"""AI classification of library recipes and ingredient keys, cached in SQLite (N2, ADR-011)."""

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmError, LlmTruncatedError, RecipeClassifier
from mealie_manager.clock import Clock
from mealie_manager.db.models import RecipeCache
from mealie_manager.db.repositories import ClassificationRepository, RecipeCacheRepository
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.levels import RecipeLevels, merge_levels
from mealie_manager.domain.models import Meal, Recipe, RecipeLabels, RecipeToClassify
from mealie_manager.messages import CLASSIFY_FAILED, CLASSIFY_INGREDIENTS_FAILED
from mealie_manager.services.progress import NO_PROGRESS, ProgressReporter, RunStep
from mealie_manager.services.providers import ProviderService

RECIPE_BATCH_SIZE = 50
INGREDIENT_BATCH_SIZE = 80
DISH_BATCH_SIZE = 50

logger = logging.getLogger(__name__)

type Step = Literal["recipes", "ingredients", "dishes"]


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    """The labels that are valid now, and which step failed, if one did.

    ``recipes_failed`` also covers a provider that could not be used at all.
    """

    meal_fit: Mapping[str, frozenset[Meal]] = field(default_factory=dict)  # empty set: not a meal
    ingredients: Mapping[str, IngredientLabel] = field(default_factory=dict)
    recipes_failed: bool = False
    ingredients_failed: bool = False
    dish_names: Mapping[str, str] = field(default_factory=dict)  # valid names by recipe id
    dishes_failed: bool = False
    levels: Mapping[str, RecipeLevels] = field(default_factory=dict)  # the AI's, by recipe id


def with_ai_levels(recipes: Sequence[Recipe], labels: ClassificationResult) -> tuple[Recipe, ...]:
    """The recipes with the AI's levels wherever Mealie gives none (F79)."""
    return tuple(
        replace(recipe, levels=merge_levels(recipe.levels, labels.levels[recipe.id]))
        if recipe.id in labels.levels
        else recipe
        for recipe in recipes
    )


@dataclass(frozen=True, slots=True)
class DishNameResult:
    """A web title's dish name, or None; ``failed`` means the request could not be made."""

    name: str | None
    failed: bool


@dataclass(frozen=True, slots=True)
class SuggestionLabels:
    """A web suggestion's labels; ``meals`` None means it could not be classified (fits all)."""

    meals: frozenset[Meal] | None
    ingredients: Mapping[str, IngredientLabel]
    levels: RecipeLevels = field(default_factory=RecipeLevels)  # the AI's


def failure_message(result: ClassificationResult, provider_name: str | None) -> str | None:
    """The notice for a failed step, the recipe one first; None when nothing failed (N2)."""
    if result.recipes_failed:
        return CLASSIFY_FAILED.format(name=provider_name)
    if result.ingredients_failed:
        return CLASSIFY_INGREDIENTS_FAILED.format(name=provider_name)
    if result.dishes_failed:
        return CLASSIFY_FAILED.format(name=provider_name)
    return None


def _batches[T](items: Sequence[T], size: int) -> list[Sequence[T]]:
    return [items[start : start + size] for start in range(0, len(items), size)]


def _split_on_cut_off[T](items: Sequence[T], request: Callable[[Sequence[T]], None]) -> None:
    """Call ``request``; on LlmTruncatedError halve and retry each half, down to one item."""
    try:
        request(items)
    except LlmTruncatedError:
        if len(items) <= 1:
            raise
        middle = len(items) // 2
        _split_on_cut_off(items[:middle], request)
        _split_on_cut_off(items[middle:], request)


class ClassificationService:
    """Label recipes and ingredient keys that have no cached label, or changed in Mealie."""

    def __init__(self, session: Session, providers: ProviderService, clock: Clock) -> None:
        self._session = session
        self._providers = providers
        self._clock = clock
        self._cache = RecipeCacheRepository(session)
        self._labels = ClassificationRepository(session)

    def classify(self, reporter: ProgressReporter = NO_PROGRESS) -> ClassificationResult:
        """Classify what is pending and return the valid labels (N2).

        Without a linked provider that has a model nothing is requested and the cache tables are
        not read. A cut-off batch is split and retried. A failure ends the run, keeps what was
        already stored, and marks the failed step; it never raises. ``reporter`` gets the
        ``sort`` step, skipped when there is nothing to do.
        """
        if self._providers.active_name() is None:
            reporter.skip(RunStep.SORT)
            return ClassificationResult()
        classifier = self._classifier("recipes")
        if classifier is None:
            reporter.start(RunStep.SORT)
            return self._reported(self._result(recipes_failed=True), reporter)
        recipes, keys, dishes = self._pending()
        if not recipes and not keys and not dishes:
            reporter.skip(RunStep.SORT)
            return self._result()
        reporter.start(RunStep.SORT)
        failed = self._run(classifier, recipes, keys, dishes)
        result = self._result(
            recipes_failed=failed == "recipes",
            ingredients_failed=failed == "ingredients",
            dishes_failed=failed == "dishes",
        )
        return self._reported(result, reporter)

    def provider_name(self) -> str | None:
        """Display name of the provider that classifies, or None when AI is off."""
        return self._providers.active_display_name()

    def _reported(
        self, result: ClassificationResult, reporter: ProgressReporter
    ) -> ClassificationResult:
        message = failure_message(result, self.provider_name())
        if message is None:
            reporter.done(RunStep.SORT)
        else:
            reporter.warn(RunStep.SORT, message)
        return result

    def labels(self) -> ClassificationResult:
        """The stored labels that are still valid, with no request; empty without a provider."""
        if self._providers.active_name() is None:
            return ClassificationResult()
        return self._result()

    def classify_suggestion(self, name: str, keys: Sequence[str]) -> SuggestionLabels:
        """Classify one web suggestion from its test-scrape name and keys (N2, C8).

        Only ingredient labels are stored; the meal fit and levels are returned, not kept here.
        Without a linked provider nothing is requested. A failure never raises: ``meals`` is
        None, the levels are unknown and the labels already stored are returned.
        """
        if self._providers.active_name() is None:
            return SuggestionLabels(None, {})
        wanted = sorted(set(keys))
        classifier = self._classifier("recipes")
        if classifier is None:
            return SuggestionLabels(None, self._known(wanted))
        recipe = self._suggestion_recipe(classifier, name, wanted)
        known = self._labels.ingredient_rows()
        missing = [key for key in wanted if key not in known]
        if missing:
            try:
                _split_on_cut_off(missing, lambda part: self._ingredient_batch(classifier, part))
            except LlmError as exc:
                self._log_failure("ingredients", type(exc).__name__)
        if recipe is None:
            return SuggestionLabels(None, self._known(wanted))
        return SuggestionLabels(recipe.meals, self._known(wanted), recipe.levels)

    def _classifier(self, step: Step) -> RecipeClassifier | None:
        """The provider's classifier, or None (logged) when it cannot be built."""
        try:
            classifier = self._providers.classifier()
        except LlmError as exc:
            self._log_failure(step, type(exc).__name__)
            return None
        if classifier is None:
            self._log_failure(step, "NoClassifier")
        return classifier

    def _log_failure(self, step: Step, error: str) -> None:
        """One warning per failure; never a key, an exception message or reply text."""
        logger.warning(
            "Classification failed: provider=%s model=%s step=%s error=%s",
            self._providers.active_name(),
            self._providers.active_model(),
            step,
            error,
        )

    def _suggestion_recipe(
        self, classifier: RecipeClassifier, name: str, keys: Sequence[str]
    ) -> RecipeLabels | None:
        try:
            labels = classifier.classify_recipes([RecipeToClassify("web", name, tuple(keys))])
        except LlmError as exc:
            self._log_failure("recipes", type(exc).__name__)
            return None
        return labels.get("web")

    def _known(self, keys: Sequence[str]) -> dict[str, IngredientLabel]:
        stored = self._labels.ingredient_rows()
        return {key: stored[key] for key in keys if key in stored}

    def name_dish(self, title: str) -> DishNameResult:
        """The dish name of one web preview title, never stored (ADR-023).

        Without a linked provider nothing is requested. A failure never raises: ``failed`` is
        set and the failure is logged. A reply that leaves the title out gives no name and no
        failure.
        """
        if self._providers.active_name() is None:
            return DishNameResult(None, False)
        classifier = self._classifier("dishes")
        if classifier is None:
            return DishNameResult(None, True)
        try:
            names = classifier.classify_dish_names([("web", title)])
        except LlmError as exc:
            self._log_failure("dishes", type(exc).__name__)
            return DishNameResult(None, True)
        return DishNameResult(names.get("web"), False)

    def _pending(self) -> tuple[list[RecipeCache], list[str], list[RecipeCache]]:
        """New or changed recipes, ingredient keys with no label, and recipes with no dish name.

        A recipe needs both its meal-fit row and its levels row to be current.
        """
        recipes = self._cache.all()
        fitted = self._labels.recipe_rows()
        levelled = self._labels.level_rows()
        pending = [
            row
            for row in recipes
            if row.mealie_id not in fitted
            or fitted[row.mealie_id][1] != row.date_updated
            or row.mealie_id not in levelled
            or levelled[row.mealie_id][1] != row.date_updated
        ]
        known = self._labels.ingredient_rows()
        keys = sorted({key for row in recipes for key in row.ingredient_keys} - set(known))
        named = self._labels.dish_rows()
        unnamed = [
            row
            for row in recipes
            if row.mealie_id not in named or named[row.mealie_id][1] != row.date_updated
        ]
        return pending, keys, unnamed

    def _run(
        self,
        classifier: RecipeClassifier,
        pending: Sequence[RecipeCache],
        keys: Sequence[str],
        unnamed: Sequence[RecipeCache],
    ) -> Step | None:
        """Classify recipes, keys, then dish names, one transaction per request; what failed."""
        step: Step = "recipes"
        try:
            for batch in _batches(pending, RECIPE_BATCH_SIZE):
                _split_on_cut_off(batch, lambda part: self._recipe_batch(classifier, part))
            step = "ingredients"
            for key_batch in _batches(keys, INGREDIENT_BATCH_SIZE):
                _split_on_cut_off(key_batch, lambda part: self._ingredient_batch(classifier, part))
            step = "dishes"
            for dish_batch in _batches(unnamed, DISH_BATCH_SIZE):
                _split_on_cut_off(dish_batch, lambda part: self._dish_batch(classifier, part))
        except LlmError as exc:
            self._log_failure(step, type(exc).__name__)
            return step
        return None

    def _recipe_batch(self, classifier: RecipeClassifier, batch: Sequence[RecipeCache]) -> None:
        """One request, stored and committed; provider errors propagate."""
        request = [
            RecipeToClassify(row.mealie_id, row.name, tuple(sorted(row.ingredient_keys)))
            for row in batch
        ]
        labels = classifier.classify_recipes(request)
        updated = {row.mealie_id: row.date_updated for row in batch}
        now = self._clock.now()
        self._labels.upsert_recipes(
            {mealie_id: (found.meals, updated[mealie_id]) for mealie_id, found in labels.items()},
            now,
        )
        self._labels.upsert_levels(
            {mealie_id: (found.levels, updated[mealie_id]) for mealie_id, found in labels.items()},
            now,
        )
        self._session.commit()

    def _ingredient_batch(self, classifier: RecipeClassifier, keys: Sequence[str]) -> None:
        """One request, stored and committed; provider errors propagate."""
        labels = classifier.classify_ingredients(keys)
        self._labels.upsert_ingredients(labels, self._clock.now())
        self._session.commit()

    def _dish_batch(self, classifier: RecipeClassifier, batch: Sequence[RecipeCache]) -> None:
        """One request, stored and committed; provider errors propagate."""
        names = classifier.classify_dish_names([(row.mealie_id, row.name) for row in batch])
        updated = {row.mealie_id: row.date_updated for row in batch}
        self._labels.upsert_dish_names(
            {mealie_id: (name, updated[mealie_id]) for mealie_id, name in names.items()},
            self._clock.now(),
        )
        self._session.commit()

    def _result(
        self,
        *,
        recipes_failed: bool = False,
        ingredients_failed: bool = False,
        dishes_failed: bool = False,
    ) -> ClassificationResult:
        """Labels still matching Mealie's updated time, and every ingredient label."""
        stored = self._labels.recipe_rows()
        named = self._labels.dish_rows()
        levelled = self._labels.level_rows()
        cached = self._cache.all()
        levels = {
            row.mealie_id: levelled[row.mealie_id][0]
            for row in cached
            if row.mealie_id in levelled and levelled[row.mealie_id][1] == row.date_updated
        }
        meal_fit = {
            row.mealie_id: stored[row.mealie_id][0]
            for row in cached
            if row.mealie_id in stored and stored[row.mealie_id][1] == row.date_updated
        }
        dish_names = {
            row.mealie_id: named[row.mealie_id][0]
            for row in cached
            if row.mealie_id in named and named[row.mealie_id][1] == row.date_updated
        }
        return ClassificationResult(
            meal_fit,
            self._labels.ingredient_rows(),
            recipes_failed,
            ingredients_failed,
            dish_names,
            dishes_failed,
            levels=levels,
        )
