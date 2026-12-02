"""AI classification of library recipes and ingredient keys, cached in SQLite (N2, ADR-011)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from mealie_manager.clients.llm.base import LlmError, RecipeClassifier
from mealie_manager.clock import Clock
from mealie_manager.db.models import RecipeCache
from mealie_manager.db.repositories import ClassificationRepository, RecipeCacheRepository
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.models import Meal, RecipeToClassify
from mealie_manager.services.providers import ProviderService

RECIPE_BATCH_SIZE = 50
INGREDIENT_BATCH_SIZE = 200


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    """The labels that are valid now. ``failed`` is set when a request or the provider failed."""

    meal_fit: Mapping[str, frozenset[Meal]] = field(default_factory=dict)  # empty set: not a meal
    ingredients: Mapping[str, IngredientLabel] = field(default_factory=dict)
    failed: bool = False


@dataclass(frozen=True, slots=True)
class SuggestionLabels:
    """A web suggestion's labels; ``meals`` None means it could not be classified (fits all)."""

    meals: frozenset[Meal] | None
    ingredients: Mapping[str, IngredientLabel]


def _batches[T](items: Sequence[T], size: int) -> list[Sequence[T]]:
    return [items[start : start + size] for start in range(0, len(items), size)]


class ClassificationService:
    """Label recipes and ingredient keys that have no cached label, or changed in Mealie."""

    def __init__(self, session: Session, providers: ProviderService, clock: Clock) -> None:
        self._session = session
        self._providers = providers
        self._clock = clock
        self._cache = RecipeCacheRepository(session)
        self._labels = ClassificationRepository(session)

    def classify(self) -> ClassificationResult:
        """Classify what is pending and return the valid labels (N2).

        Without a linked provider that has a model nothing is requested and the cache tables are
        not read. A failure ends the run, keeps earlier batches, and sets ``failed``; it never
        raises.
        """
        if self._providers.active_name() is None:
            return ClassificationResult()
        try:
            classifier = self._providers.classifier()
        except LlmError:
            return self._result(failed=True)
        if classifier is None:
            return self._result(failed=True)
        failed = not self._run(classifier)
        return self._result(failed=failed)

    def labels(self) -> ClassificationResult:
        """The stored labels that are still valid, with no request; empty without a provider."""
        if self._providers.active_name() is None:
            return ClassificationResult()
        return self._result(failed=False)

    def classify_suggestion(self, name: str, keys: Sequence[str]) -> SuggestionLabels:
        """Classify one web suggestion from its test-scrape name and keys (N2, C8).

        Only ingredient labels are stored; the meal fit is returned, never kept. Without a
        linked provider nothing is requested. A failure never raises: ``meals`` is None and the
        labels already stored are returned.
        """
        if self._providers.active_name() is None:
            return SuggestionLabels(None, {})
        wanted = sorted(set(keys))
        try:
            classifier = self._providers.classifier()
        except LlmError:
            classifier = None
        if classifier is None:
            return SuggestionLabels(None, self._known(wanted))
        meals = self._suggestion_meals(classifier, name, wanted)
        known = self._labels.ingredient_rows()
        missing = [key for key in wanted if key not in known]
        if missing:
            try:
                self._labels.upsert_ingredients(
                    classifier.classify_ingredients(missing), self._clock.now()
                )
                self._session.commit()
            except LlmError:
                pass
        return SuggestionLabels(meals, self._known(wanted))

    def _suggestion_meals(
        self, classifier: RecipeClassifier, name: str, keys: Sequence[str]
    ) -> frozenset[Meal] | None:
        try:
            labels = classifier.classify_recipes([RecipeToClassify("web", name, tuple(keys))])
        except LlmError:
            return None
        return labels.get("web")

    def _known(self, keys: Sequence[str]) -> dict[str, IngredientLabel]:
        stored = self._labels.ingredient_rows()
        return {key: stored[key] for key in keys if key in stored}

    def _run(self, classifier: RecipeClassifier) -> bool:
        """Classify recipes, then keys, one transaction per batch; False after the first error."""
        recipes = self._cache.all()
        done = self._labels.recipe_rows()
        pending = [
            row
            for row in recipes
            if row.mealie_id not in done or done[row.mealie_id][1] != row.date_updated
        ]
        for batch in _batches(pending, RECIPE_BATCH_SIZE):
            if not self._recipe_batch(classifier, batch):
                return False
        known = self._labels.ingredient_rows()
        keys = sorted({key for row in recipes for key in row.ingredient_keys} - set(known))
        for key_batch in _batches(keys, INGREDIENT_BATCH_SIZE):
            if not self._ingredient_batch(classifier, key_batch):
                return False
        return True

    def _recipe_batch(self, classifier: RecipeClassifier, batch: Sequence[RecipeCache]) -> bool:
        request = [
            RecipeToClassify(row.mealie_id, row.name, tuple(sorted(row.ingredient_keys)))
            for row in batch
        ]
        try:
            labels = classifier.classify_recipes(request)
        except LlmError:
            return False
        updated = {row.mealie_id: row.date_updated for row in batch}
        self._labels.upsert_recipes(
            {mealie_id: (meals, updated[mealie_id]) for mealie_id, meals in labels.items()},
            self._clock.now(),
        )
        self._session.commit()
        return True

    def _ingredient_batch(self, classifier: RecipeClassifier, keys: Sequence[str]) -> bool:
        try:
            labels = classifier.classify_ingredients(keys)
        except LlmError:
            return False
        self._labels.upsert_ingredients(labels, self._clock.now())
        self._session.commit()
        return True

    def _result(self, *, failed: bool) -> ClassificationResult:
        """Labels still matching Mealie's updated time, and every ingredient label."""
        stored = self._labels.recipe_rows()
        meal_fit = {
            row.mealie_id: stored[row.mealie_id][0]
            for row in self._cache.all()
            if row.mealie_id in stored and stored[row.mealie_id][1] == row.date_updated
        }
        return ClassificationResult(meal_fit, self._labels.ingredient_rows(), failed)
