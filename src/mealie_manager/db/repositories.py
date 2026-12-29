"""Repositories: the only place that builds SQLAlchemy queries."""

import datetime as dt
from collections.abc import Collection, Mapping, Sequence

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from mealie_manager.db.models import (
    AppSettings,
    DeniedUrl,
    IngredientClassification,
    LlmProvider,
    Plan,
    PlanSlot,
    RecipeAiLevels,
    RecipeCache,
    RecipeClassification,
    RecipeDishName,
    SiteRule,
    Suggestion,
)
from mealie_manager.domain.edits import SlotState
from mealie_manager.domain.ingredients import IngredientLabel
from mealie_manager.domain.levels import MeasureLevel, RecipeLevels, ai_levels
from mealie_manager.domain.models import (
    MEAL_ORDER,
    CountedMeal,
    Meal,
    PlanStatus,
    SaveStatus,
    SlotKind,
)
from mealie_manager.domain.planner import PlannedSlot

SETTINGS_ID = 1
_MEAL_RANK = {meal.value: rank for rank, meal in enumerate(MEAL_ORDER)}


class RecipeCacheRepository:
    """Access to the ``recipe_cache`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def all(self) -> Sequence[RecipeCache]:
        return self._session.scalars(select(RecipeCache).order_by(RecipeCache.name)).all()

    def upsert(
        self,
        *,
        mealie_id: str,
        slug: str,
        name: str,
        servings: int | None,
        org_url: str | None,
        date_updated: str | None,
        ingredient_keys: Collection[str],
        tags: Collection[str] = (),
        calorie_level: str | None = None,
        protein_level: str | None = None,
    ) -> None:
        self._session.merge(
            RecipeCache(
                mealie_id=mealie_id,
                slug=slug,
                name=name,
                servings=servings,
                org_url=org_url,
                date_updated=date_updated,
                ingredient_keys=sorted(ingredient_keys),
                tags=sorted(tags),
                calorie_level=calorie_level,
                protein_level=protein_level,
            )
        )

    def delete_missing(self, keep_ids: Collection[str]) -> None:
        """Remove cached recipes whose id is not in ``keep_ids``."""
        keep = set(keep_ids)
        stale = [row.mealie_id for row in self.all() if row.mealie_id not in keep]
        if stale:
            self._session.execute(delete(RecipeCache).where(RecipeCache.mealie_id.in_(stale)))


def _level_word(measure: MeasureLevel | None) -> str | None:
    return None if measure is None else measure.level.value


class ClassificationRepository:
    """Access to what the AI said: ``recipe_classifications``, ``recipe_ai_levels``,
    ``ingredient_classifications`` and ``recipe_dish_names`` (N2)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def recipe_rows(self) -> dict[str, tuple[frozenset[Meal], str | None]]:
        """Meal fit and the source updated time per recipe id."""
        rows = self._session.scalars(select(RecipeClassification)).all()
        return {
            row.mealie_id: (frozenset(Meal(meal) for meal in row.meal_fit), row.source_updated)
            for row in rows
        }

    def level_rows(self) -> dict[str, tuple[RecipeLevels, str | None]]:
        """The AI's levels and the source updated time per recipe id."""
        rows = self._session.scalars(select(RecipeAiLevels)).all()
        return {
            row.mealie_id: (ai_levels(row.calorie, row.protein, row.cost), row.source_updated)
            for row in rows
        }

    def upsert_levels(
        self, rows: Mapping[str, tuple[RecipeLevels, str | None]], now: dt.datetime
    ) -> None:
        """Store level words (null when not known) and the time they were made."""
        for mealie_id, (levels, source_updated) in rows.items():
            self._session.merge(
                RecipeAiLevels(
                    mealie_id=mealie_id,
                    calorie=_level_word(levels.calorie),
                    protein=_level_word(levels.protein),
                    cost=_level_word(levels.cost),
                    source_updated=source_updated,
                    classified_at=now,
                )
            )

    def ingredient_rows(self) -> dict[str, IngredientLabel]:
        """The label per ingredient key."""
        rows = self._session.scalars(select(IngredientClassification)).all()
        return {row.key: IngredientLabel(row.canonical_name, row.perishable) for row in rows}

    def upsert_recipes(
        self, rows: Mapping[str, tuple[frozenset[Meal], str | None]], now: dt.datetime
    ) -> None:
        """Store labels (meal fit as a list in meal order) and the time they were made."""
        for mealie_id, (meals, source_updated) in rows.items():
            self._session.merge(
                RecipeClassification(
                    mealie_id=mealie_id,
                    meal_fit=[meal.value for meal in MEAL_ORDER if meal in meals],
                    source_updated=source_updated,
                    classified_at=now,
                )
            )

    def upsert_ingredients(self, rows: Mapping[str, IngredientLabel], now: dt.datetime) -> None:
        """Store ingredient labels and the time they were made."""
        for key, label in rows.items():
            self._session.merge(
                IngredientClassification(
                    key=key,
                    canonical_name=label.canonical_name,
                    perishable=label.perishable,
                    classified_at=now,
                )
            )

    def dish_rows(self) -> dict[str, tuple[str, str | None]]:
        """Dish name and the source updated time per recipe id."""
        rows = self._session.scalars(select(RecipeDishName)).all()
        return {row.mealie_id: (row.dish_name, row.source_updated) for row in rows}

    def upsert_dish_names(
        self, rows: Mapping[str, tuple[str, str | None]], now: dt.datetime
    ) -> None:
        """Store dish names and the time they were made."""
        for mealie_id, (dish_name, source_updated) in rows.items():
            self._session.merge(
                RecipeDishName(
                    mealie_id=mealie_id,
                    dish_name=dish_name,
                    source_updated=source_updated,
                    classified_at=now,
                )
            )

    def delete_missing_recipes(self, keep_ids: Collection[str]) -> None:
        """Remove recipe labels, dish names and AI levels whose recipe is not in ``keep_ids``."""
        # Single DELETEs: they must not read the tables, so a library with no provider never does.
        keep = set(keep_ids)
        self._session.execute(
            delete(RecipeClassification).where(RecipeClassification.mealie_id.not_in(keep))
        )
        self._session.execute(delete(RecipeDishName).where(RecipeDishName.mealie_id.not_in(keep)))
        self._session.execute(delete(RecipeAiLevels).where(RecipeAiLevels.mealie_id.not_in(keep)))


def _counted_rows(counted: Sequence[CountedMeal]) -> list[dict[str, str]]:
    return [
        {
            "date": meal.date.isoformat(),
            "meal": meal.meal,
            "recipe_id": meal.recipe_id,
            "name": meal.name,
        }
        for meal in counted
    ]


def stored_counted(plan: Plan) -> tuple[CountedMeal, ...]:
    """The meals already in Mealie that ``plan`` counted, in stored order (F82)."""
    return tuple(
        CountedMeal(dt.date.fromisoformat(row["date"]), row["meal"], row["recipe_id"], row["name"])
        for row in plan.counted_meals
    )


class PlanRepository:
    """Access to ``plans`` and ``plan_slots``."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        *,
        created_at: dt.datetime,
        start: dt.date,
        days: int,
        people: int,
        meals: list[str],
        leftovers: str,
        seed: int,
        slots: Sequence[PlannedSlot],
        exhaustive: bool = True,
        classification_failed: bool = False,
        ingredients_failed: bool = False,
        preferences: Sequence[str] = (),
        reuse_existing: bool = False,
        counted: Sequence[CountedMeal] = (),
    ) -> int:
        """Store a draft plan with one slot per entry of ``slots``; return its id."""
        plan = Plan(
            created_at=created_at,
            start_date=start,
            days=days,
            people=people,
            meals=meals,
            leftovers=leftovers,
            seed=seed,
            status=PlanStatus.DRAFT.value,
            exhaustive=exhaustive,
            classification_failed=classification_failed,
            ingredients_failed=ingredients_failed,
            preferences=list(preferences),
            reuse_existing=reuse_existing,
            counted_meals=_counted_rows(counted),
        )
        self._session.add(plan)
        self._session.flush()
        self._add_slots(plan.id, slots)
        return plan.id

    def _add_slots(self, plan_id: int, slots: Sequence[PlannedSlot]) -> None:
        """Insert one row per planned slot and link leftovers to their source rows."""
        rows = [
            PlanSlot(
                plan_id=plan_id,
                date=planned.slot.date,
                meal=planned.slot.meal.value,
                kind=(SlotKind.EMPTY if planned.recipe is None else planned.kind).value,
                mealie_recipe_id=None if planned.recipe is None else planned.recipe.id,
                recipe_name=None if planned.recipe is None else planned.recipe.name,
                save_status=SaveStatus.PENDING.value,
            )
            for planned in slots
        ]
        self._session.add_all(rows)
        self._session.flush()
        pairs = list(zip(slots, rows, strict=True))
        by_slot = {(planned.slot.date, planned.slot.meal): row for planned, row in pairs}
        for planned, row in pairs:
            if planned.leftover_of is not None:
                origin = by_slot[(planned.leftover_of.date, planned.leftover_of.meal)]
                row.leftover_of_slot_id = origin.id
        self._session.flush()

    def get(self, plan_id: int) -> Plan | None:
        return self._session.get(Plan, plan_id)

    def newest_first(self) -> list[Plan]:
        """Every plan, the latest made first."""
        query = select(Plan).order_by(Plan.created_at.desc(), Plan.id.desc())
        return list(self._session.scalars(query))

    def slot(self, plan_id: int, slot_id: int) -> PlanSlot | None:
        """One slot of the plan; None when it does not exist or belongs to another plan."""
        return self._session.scalars(
            select(PlanSlot).where(PlanSlot.plan_id == plan_id, PlanSlot.id == slot_id)
        ).one_or_none()

    def replace_slots(self, plan_id: int, slots: Sequence[PlannedSlot]) -> None:
        """Delete the plan's slots and store ``slots`` in their place.

        Entries already written to Mealie for the old slots move to the plan's stale list.
        """
        for row in self.slots(plan_id):
            self._retire_entry(plan_id, row)
        self._session.execute(delete(PlanSlot).where(PlanSlot.plan_id == plan_id))
        self._add_slots(plan_id, slots)

    def _retire_entry(self, plan_id: int, row: PlanSlot) -> None:
        """Move the row's Mealie entry id (if any) to the plan's stale list."""
        entry_id = row.mealie_entry_id
        plan = self.get(plan_id)
        if entry_id is None or plan is None:
            return
        stale = {"id": entry_id, "date": row.date.isoformat(), "meal": row.meal}
        plan.stale_entry_ids = [*plan.stale_entry_ids, stale]
        row.mealie_entry_id = None

    def stale_entries(self, plan_id: int) -> list[dict[str, str]]:
        """Entries that still have to be deleted from Mealie (id, date, meal)."""
        plan = self.get(plan_id)
        return [] if plan is None else [dict(item) for item in plan.stale_entry_ids]

    def drop_stale(self, plan_id: int, entry_id: str) -> None:
        """Forget a stale entry once Mealie no longer has it."""
        plan = self.get(plan_id)
        if plan is not None:
            plan.stale_entry_ids = [item for item in plan.stale_entry_ids if item["id"] != entry_id]

    def set_list_id(self, plan_id: int, list_id: str) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(mealie_list_id=list_id))

    def add_listed_recipe(self, plan_id: int, recipe_id: str) -> None:
        """Record that the recipe reached the plan's shopping list (ADR-018)."""
        plan = self.get(plan_id)
        if plan is not None and recipe_id not in plan.listed_recipe_ids:
            # reassigned: an in-place append on a JSON column is not detected
            plan.listed_recipe_ids = [*plan.listed_recipe_ids, recipe_id]

    def set_seed(self, plan_id: int, seed: int) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(seed=seed))

    def set_counted_meals(self, plan_id: int, counted: Sequence[CountedMeal]) -> None:
        self._session.execute(
            update(Plan).where(Plan.id == plan_id).values(counted_meals=_counted_rows(counted))
        )

    def set_discovery_status(self, plan_id: int, value: str | None) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(discovery_status=value))

    def set_exhaustive(self, plan_id: int, exhaustive: bool) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(exhaustive=exhaustive))

    def set_classification_failed(
        self, plan_id: int, failed: bool, ingredients_failed: bool
    ) -> None:
        """Record which classification step failed on the plan's latest run."""
        self._session.execute(
            update(Plan)
            .where(Plan.id == plan_id)
            .values(classification_failed=failed, ingredients_failed=ingredients_failed)
        )

    def mark_classification_failed(self, plan_id: int) -> None:
        """Flag the plan's classification as failed; the ingredient flag is left alone."""
        self._session.execute(
            update(Plan).where(Plan.id == plan_id).values(classification_failed=True)
        )

    def apply_states(self, plan_id: int, states: Sequence[SlotState]) -> None:
        """Write edited slot states; each changed row goes back to pending (F10)."""
        rows = {(row.date, row.meal): row for row in self.slots(plan_id)}
        for state in states:
            row = rows[state.key]
            origin = None if state.source is None else rows[state.source].id
            wanted = (state.kind.value, state.recipe_id, state.recipe_name, origin)
            if wanted == (row.kind, row.mealie_recipe_id, row.recipe_name, row.leftover_of_slot_id):
                continue
            self._retire_entry(plan_id, row)
            row.kind = state.kind.value
            row.mealie_recipe_id = state.recipe_id
            row.recipe_name = state.recipe_name
            row.leftover_of_slot_id = origin
            row.save_status = SaveStatus.PENDING.value
            row.save_error = None
        self._session.flush()

    def slots(self, plan_id: int) -> list[PlanSlot]:
        """The plan's slots by date, then breakfast, lunch, dinner, then id."""
        rows = self._session.scalars(select(PlanSlot).where(PlanSlot.plan_id == plan_id)).all()
        return sorted(rows, key=lambda row: (row.date, _MEAL_RANK.get(row.meal, 99), row.id))

    def set_slot_result(
        self, slot_id: int, status: str, error: str | None, entry_id: str | None = None
    ) -> None:
        """Store the outcome of the latest save attempt; ``entry_id`` is kept on success."""
        values: dict[str, str | None] = {"save_status": status, "save_error": error}
        if entry_id is not None:
            values["mealie_entry_id"] = entry_id
        self._session.execute(update(PlanSlot).where(PlanSlot.id == slot_id).values(**values))

    def set_status(self, plan_id: int, status: str) -> None:
        self._session.execute(update(Plan).where(Plan.id == plan_id).values(status=status))


class SuggestionRepository:
    """Access to the ``suggestions`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(
        self,
        *,
        plan_id: int,
        url: str,
        domain: str,
        title: str,
        servings: int | None,
        ingredients: Sequence[str],
        placement: str,
        target_slot_id: int | None = None,
        status: str = "pending",
        mealie_recipe_id: str | None = None,
        levels: Mapping[str, Mapping[str, str]] | None = None,
    ) -> int:
        """Store a suggestion as given; return its id."""
        row = Suggestion(
            levels={name: dict(value) for name, value in (levels or {}).items()},
            plan_id=plan_id,
            url=url,
            domain=domain,
            title=title,
            servings=servings,
            ingredients=list(ingredients),
            placement=placement,
            target_slot_id=target_slot_id,
            status=status,
            mealie_recipe_id=mealie_recipe_id,
        )
        self._session.add(row)
        self._session.flush()
        return row.id

    def for_plan(self, plan_id: int) -> list[Suggestion]:
        return list(
            self._session.scalars(
                select(Suggestion).where(Suggestion.plan_id == plan_id).order_by(Suggestion.id)
            ).all()
        )

    def get(self, suggestion_id: int) -> Suggestion | None:
        return self._session.get(Suggestion, suggestion_id)

    def set_status(
        self, suggestion_id: int, status: str, *, mealie_recipe_id: str | None = None
    ) -> None:
        """Change the status; ``mealie_recipe_id`` is stored when given and kept otherwise."""
        values: dict[str, str | None] = {"status": status}
        if mealie_recipe_id is not None:
            values["mealie_recipe_id"] = mealie_recipe_id
        self._session.execute(
            update(Suggestion).where(Suggestion.id == suggestion_id).values(**values)
        )

    def record_import(self, suggestion_id: int, slug: str) -> None:
        """Store the slug Mealie returned; the import is then done (ADR-018)."""
        self._session.execute(
            update(Suggestion).where(Suggestion.id == suggestion_id).values(imported_slug=slug)
        )

    def record_readback_error(self, suggestion_id: int, error: str) -> None:
        """Store why reading the imported recipe back failed."""
        self._session.execute(
            update(Suggestion).where(Suggestion.id == suggestion_id).values(readback_error=error)
        )

    def finish_import(self, suggestion_id: int, status: str, mealie_recipe_id: str) -> None:
        """Record a read-back recipe: status and recipe id set, any read-back error cleared."""
        self._session.execute(
            update(Suggestion)
            .where(Suggestion.id == suggestion_id)
            .values(status=status, mealie_recipe_id=mealie_recipe_id, readback_error=None)
        )

    def delete(self, suggestion_id: int) -> None:
        """Remove one suggestion."""
        self._session.execute(delete(Suggestion).where(Suggestion.id == suggestion_id))

    def delete_for_plan(self, plan_id: int) -> None:
        self._session.execute(delete(Suggestion).where(Suggestion.plan_id == plan_id))


class DeniedUrlRepository:
    """Access to the ``denied_urls`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, url: str, denied_at: dt.datetime) -> None:
        """Remember a denied URL; denying it again is harmless."""
        self._session.merge(DeniedUrl(url=url, denied_at=denied_at))
        self._session.flush()

    def is_denied(self, url: str) -> bool:
        return self._session.get(DeniedUrl, url) is not None

    def count(self) -> int:
        return int(self._session.scalar(select(func.count()).select_from(DeniedUrl)) or 0)

    def clear(self) -> int:
        """Forget every denied URL; return how many were removed."""
        result = self._session.execute(delete(DeniedUrl))
        return int(result.rowcount)  # type: ignore[attr-defined]  # CursorResult has rowcount


class SiteRuleRepository:
    """Access to the ``site_rules`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def all(self) -> Sequence[SiteRule]:
        return self._session.scalars(select(SiteRule).order_by(SiteRule.domain)).all()

    def set(self, domain: str, rule: str) -> None:
        """Store the rule for a domain, replacing any earlier one."""
        self._session.merge(SiteRule(domain=domain, rule=rule))
        self._session.flush()

    def delete(self, domain: str) -> bool:
        """Remove a domain; True when it was there."""
        row = self._session.get(SiteRule, domain)
        if row is None:
            return False
        self._session.delete(row)
        self._session.flush()
        return True


class LlmProviderRepository:
    """Access to the ``llm_providers`` table."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, name: str) -> LlmProvider | None:
        return self._session.get(LlmProvider, name)

    def all(self) -> Sequence[LlmProvider]:
        return self._session.scalars(select(LlmProvider).order_by(LlmProvider.provider)).all()

    def upsert(self, name: str, api_key_enc: str, chosen_model: str | None) -> None:
        """Store the encrypted key and chosen model for a provider, replacing any earlier row."""
        self._session.merge(
            LlmProvider(provider=name, api_key_enc=api_key_enc, chosen_model=chosen_model)
        )
        self._session.flush()

    def set_model(self, name: str, chosen_model: str) -> bool:
        """Change only the chosen model of a linked provider; True when the row exists."""
        row = self._session.get(LlmProvider, name)
        if row is None:
            return False
        row.chosen_model = chosen_model
        self._session.flush()
        return True

    def delete(self, name: str) -> bool:
        """Remove a provider; True when it was there."""
        row = self._session.get(LlmProvider, name)
        if row is None:
            return False
        self._session.delete(row)
        self._session.flush()
        return True


class SettingsRepository:
    """Access to the single ``app_settings`` row."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self) -> AppSettings:
        row = self._session.scalars(select(AppSettings).where(AppSettings.id == SETTINGS_ID)).one()
        self._session.refresh(row)
        return row

    def set_initial_password_hash(self, password_hash: str) -> bool:
        """Store the hash only if none exists yet; return whether a row changed."""
        result = self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID, AppSettings.admin_password_hash.is_(None))
            .values(admin_password_hash=password_hash)
        )
        return bool(result.rowcount)  # type: ignore[attr-defined]  # CursorResult has rowcount

    def set_mealie_connection(self, base_url: str, api_key_enc: str) -> None:
        """Store the Mealie base URL and the encrypted API key."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(mealie_base_url=base_url, mealie_api_key_enc=api_key_enc)
        )

    def mark_rereads_done(self) -> None:
        """Record that every recipe's detail (tags, nutrition) was re-read cleanly once."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(tags_reread_done=True, nutrition_reread_done=True)
        )

    def clear_mealie_connection(self) -> None:
        """Forget the Mealie base URL and the encrypted API key; nothing else changes."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(mealie_base_url=None, mealie_api_key_enc=None)
        )

    def set_planning(
        self, no_repeat_days: int, suggestion_count: int, staples: Sequence[str]
    ) -> None:
        """Store the planning settings; ``staples`` is saved as a JSON list."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(
                no_repeat_days=no_repeat_days,
                suggestion_count=suggestion_count,
                staples=list(staples),
            )
        )

    def replace_password_hash(self, password_hash: str) -> None:
        """Set a new hash and bump the version so older sessions stop working."""
        self._session.execute(
            update(AppSettings)
            .where(AppSettings.id == SETTINGS_ID)
            .values(
                admin_password_hash=password_hash,
                password_version=AppSettings.password_version + 1,
            )
        )
