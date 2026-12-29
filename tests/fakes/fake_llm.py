"""Fake ``RecipeUrlFinder``, ``RecipeClassifier`` and ``PlanDescriber`` (ADR-007, ADR-031). They
raise the real LLM errors for rejected keys and for missing or rejected models."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date

from mealie_manager.clients.llm.base import (
    LlmAuthError,
    LlmModelNotFoundError,
    LlmModelRejectedError,
    LlmTruncatedError,
    LlmUnavailableError,
    parse_dish_names,
    parse_ingredient_labels,
    parse_plan_description,
    parse_recipe_labels,
)
from mealie_manager.clients.llm.registry import PROVIDERS
from mealie_manager.domain.dishes import normalise_dish
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.levels import Preference
from mealie_manager.domain.models import (
    MEAL_ORDER,
    Meal,
    ModelInfo,
    PlanDescription,
    RecipeLabels,
    RecipeToClassify,
)

HOSTILE_TEXT = "HOSTILE-reply-text-9d2f61c4-must-never-be-stored"

# No default id has a family marker, so the first (newest) is the one selected.
_DEFAULT_MODELS: Mapping[str, tuple[ModelInfo, ...]] = {
    "anthropic": (ModelInfo("m1", 20, True), ModelInfo("m2", 10, True)),
    "openai": (ModelInfo("o1", 20, True), ModelInfo("o2", 10, True)),
    "gemini": (ModelInfo("g1", None, True), ModelInfo("g0", None, True)),
}


@dataclass(frozen=True)
class FinderCall:
    provider: str
    model: str | None
    excluded_domains: tuple[str, ...]
    ingredients: tuple[str, ...] = ()
    count: int = 0
    excluded_urls: tuple[str, ...] = ()
    dish_names: tuple[str, ...] = ()
    preferences: tuple[Preference, ...] = ()
    meals: tuple[Meal, ...] = ()


@dataclass
class FakeUrlFinder:
    urls: list[str] = field(default_factory=list)
    # One URL list per search, in call order; empty means every search returns ``urls``.
    replies: list[list[str]] = field(default_factory=list)
    reply_text: str | None = None
    provider: str = "anthropic"
    model: str | None = None
    api_key: str = ""
    calls: list[FinderCall] = field(default_factory=list)
    key_checks: list[str] = field(default_factory=list)
    rejected_keys: set[str] = field(default_factory=set)
    # The models the key lists; None means a small default per provider (no family markers).
    models: list[ModelInfo] | None = None
    # Model ids that searches and classification fail on, like a provider's 404 or 400.
    missing_models: set[str] = field(default_factory=set)
    rejected_models: set[str] = field(default_factory=set)
    # The names last given to ``avoid_dishes``; copied onto each search's ``FinderCall``.
    avoided_dishes: tuple[str, ...] = ()

    def avoid_dishes(self, dish_names: Sequence[str]) -> None:
        """Keep the names later searches are asked to avoid (ADR-023); records no call."""
        self.avoided_dishes = tuple(dish_names)

    # The values last given to ``prefer``; copied onto each search's ``FinderCall``.
    preferences: tuple[Preference, ...] = ()
    meals: tuple[Meal, ...] = ()

    def prefer(self, preferences: Sequence[Preference], meals: Sequence[Meal]) -> None:
        """Keep what later searches are asked to match (ADR-030); records no call."""
        self.preferences = tuple(preferences)
        self.meals = tuple(meals)

    def _display_name(self) -> str:
        spec = PROVIDERS.get(self.provider)
        return spec.display_name if spec else self.provider

    def _reject_if_bad(self) -> None:
        if self.api_key in self.rejected_keys:
            raise LlmAuthError(self._display_name())

    def reject_model(self, model: str | None) -> None:
        """Raise the real model error when ``model`` is missing or rejected."""
        if model is None:
            return
        if model in self.missing_models:
            raise LlmModelNotFoundError(self._display_name(), model)
        if model in self.rejected_models:
            raise LlmModelRejectedError(model)

    def check_key(self) -> None:
        """Record the checked key, then raise ``LlmAuthError`` if it is rejected."""
        self.key_checks.append(self.api_key)
        self._reject_if_bad()

    def list_models(self) -> list[ModelInfo]:
        """The models the key lists; raises ``LlmAuthError`` for a rejected key."""
        self.check_key()
        if self.models is not None:
            return list(self.models)
        return list(_DEFAULT_MODELS.get(self.provider, ()))

    def find_recipe_urls(
        self,
        ingredients: Sequence[str],
        count: int,
        exclude_domains: Sequence[str],
        exclude_urls: Sequence[str] = (),
    ) -> list[str]:
        self._reject_if_bad()
        self.reject_model(self.model)
        index = len(self.calls)
        self.calls.append(
            FinderCall(
                provider=self.provider,
                model=self.model,
                excluded_domains=tuple(exclude_domains),
                ingredients=tuple(ingredients),
                count=count,
                excluded_urls=tuple(exclude_urls),
                dish_names=self.avoided_dishes,
                preferences=self.preferences,
                meals=self.meals,
            )
        )
        if not self.replies:
            return list(self.urls)
        return list(self.replies[index]) if index < len(self.replies) else []


@dataclass(frozen=True)
class DescribeCall:
    description: str
    today: date
    provider: str
    model: str | None


@dataclass
class FakeDescriber:
    """Fake ``PlanDescriber``. It builds a JSON reply and runs it through the real parser."""

    provider: str = "anthropic"
    model: str | None = None
    api_key: str = ""
    fail: bool = False
    calls: list[DescribeCall] = field(default_factory=list)
    _settings: dict[str, object] = field(default_factory=dict)
    _unsupported: bool = False

    def answer(self, settings: Mapping[str, object], unsupported: bool = False) -> None:
        """Script the reply; the default is no settings and nothing unsupported."""
        self._settings = dict(settings)
        self._unsupported = unsupported

    def describe_plan(self, description: str, today: date) -> PlanDescription:
        """Record the call, then raise when ``fail`` is set."""
        spec = PROVIDERS.get(self.provider)
        name = spec.display_name if spec else self.provider
        self.calls.append(DescribeCall(description, today, self.provider, self.model))
        if self.fail:
            raise LlmUnavailableError(name)
        reply = {"settings": self._settings, "unsupported": self._unsupported}
        return parse_plan_description(json.dumps(reply), name)


@dataclass(frozen=True)
class ClassifyRequest:
    """One classification request: ``items`` are recipe names or ingredient keys."""

    kind: str  # "recipes" or "ingredients"
    items: tuple[str, ...]
    provider: str
    model: str | None


@dataclass
class FakeClassifier:
    """Fake ``RecipeClassifier``. It builds a JSON reply and runs it through the real parsers,
    so a parsing bug cannot hide behind the fake."""

    finder: FakeUrlFinder | None = None
    provider: str = "anthropic"
    model: str | None = None
    api_key: str = ""
    requests: list[ClassifyRequest] = field(default_factory=list)
    fail: bool = False
    # Ingredient requests only: fail them all, or cut off those with more keys than this.
    fail_ingredients: bool = False
    cut_off_above: int | None = None
    hostile: bool = False
    hostile_text: str = HOSTILE_TEXT
    _meal_fit: dict[str, tuple[Meal, ...]] = field(default_factory=dict)
    _labels: list[tuple[str, str, bool]] = field(default_factory=list)
    # Dish-name requests only: fail them all.
    fail_dishes: bool = False
    dishes_cut_off_above: int | None = None
    _dish_names: dict[str, str] = field(default_factory=dict)
    _levels: dict[str, dict[str, str]] = field(default_factory=dict)

    def levels(
        self,
        name: str,
        calorie: str | None = None,
        protein: str | None = None,
        cost: str | None = None,
    ) -> None:
        """Script a recipe's raw level words; an unscripted one is left out of the reply."""
        words = {"calorie": calorie, "protein": protein, "cost": cost}
        self._levels[name] = {key: word for key, word in words.items() if word is not None}

    def dish_name(self, title: str, name: str) -> None:
        """Script the dish name of a recipe or page title (ADR-023)."""
        self._dish_names[title] = name

    def meal_fit(self, name: str, *meals: str) -> None:
        """Script the meals a recipe fits; no meals means it is not a meal."""
        self._meal_fit[name] = tuple(Meal(meal) for meal in meals)

    def label(self, substring: str, canonical: str, perishable: bool) -> None:
        """Script the label for keys that contain ``substring`` (first match wins)."""
        self._labels.append((substring, canonical, perishable))

    def _display_name(self) -> str:
        spec = PROVIDERS.get(self.provider)
        return spec.display_name if spec else self.provider

    def check_key(self) -> None:
        if self.finder is not None:
            self.finder.check_key()

    def list_models(self) -> list[ModelInfo]:
        return [] if self.finder is None else self.finder.list_models()

    def _attempt(self, kind: str, items: Sequence[str]) -> None:
        """Log the request, then raise the provider errors a real adapter would."""
        if self.model is None:
            raise LlmUnavailableError(self._display_name())
        self.requests.append(ClassifyRequest(kind, tuple(items), self.provider, self.model))
        if self.finder is not None:
            self.finder.reject_model(self.model)
        if self.fail:
            raise LlmUnavailableError(self._display_name())
        if kind == "dishes":
            if self.fail_dishes:
                raise LlmUnavailableError(self._display_name())
            if self.dishes_cut_off_above is not None and len(items) > self.dishes_cut_off_above:
                raise LlmTruncatedError(self._display_name())
        if kind != "ingredients":
            return
        if self.fail_ingredients:
            raise LlmUnavailableError(self._display_name())
        if self.cut_off_above is not None and len(items) > self.cut_off_above:
            raise LlmTruncatedError(self._display_name())

    def _hostile_entry(self, extra: Mapping[str, object]) -> dict[str, object]:
        return {**extra, "notes": self.hostile_text}

    def classify_recipes(self, recipes: Sequence[RecipeToClassify]) -> dict[str, RecipeLabels]:
        if not recipes:
            return {}
        self._attempt("recipes", [recipe.name for recipe in recipes])
        entries = [
            {
                "id": recipe.id,
                "meals": [m.value for m in self._meals_for(recipe.name)],
                **self._levels.get(recipe.name, {}),
            }
            for recipe in recipes
        ]
        reply: dict[str, object] = {"recipes": entries}
        if self.hostile:
            reply["recipes"] = [
                *(self._hostile_entry(entry) for entry in entries),
                {"id": "not-requested", "meals": [self.hostile_text], "text": self.hostile_text},
            ]
            reply["text"] = self.hostile_text
        return parse_recipe_labels(
            json.dumps(reply), (recipe.id for recipe in recipes), self._display_name()
        )

    def _meals_for(self, name: str) -> tuple[Meal, ...]:
        return self._meal_fit.get(name, MEAL_ORDER)

    def classify_ingredients(self, keys: Sequence[str]) -> dict[str, IngredientLabel]:
        if not keys:
            return {}
        self._attempt("ingredients", keys)
        entries: list[dict[str, object]] = []
        for key in keys:
            canonical, perishable = self._label_for(key)
            entries.append({"key": key, "canonical_name": canonical, "perishable": perishable})
        reply: dict[str, object] = {"ingredients": entries}
        if self.hostile:
            reply["ingredients"] = [
                *(self._hostile_entry(entry) for entry in entries),
                {
                    "key": "not-requested",
                    "canonical_name": self.hostile_text,
                    "perishable": True,
                    "text": self.hostile_text,
                },
            ]
            reply["text"] = self.hostile_text
        return parse_ingredient_labels(json.dumps(reply), keys, self._display_name())

    def classify_dish_names(self, items: Sequence[tuple[str, str]]) -> dict[str, str]:
        if not items:
            return {}
        self._attempt("dishes", [title for _, title in items])
        entries: list[dict[str, object]] = []
        for item_id, title in items:
            name = self._dish_names.get(title, normalise_dish(title))
            if name:
                entries.append({"id": item_id, "dish_name": name})
        reply: dict[str, object] = {"dishes": entries}
        if self.hostile:
            reply["dishes"] = [
                *(self._hostile_entry(entry) for entry in entries),
                {"id": "not-requested", "dish_name": self.hostile_text, "text": self.hostile_text},
            ]
            reply["text"] = self.hostile_text
        return parse_dish_names(
            json.dumps(reply), (item_id for item_id, _ in items), self._display_name()
        )

    def _label_for(self, key: str) -> tuple[str, bool]:
        for substring, canonical, perishable in self._labels:
            if substring in key:
                return canonical, perishable
        return key, False
