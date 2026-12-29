"""ORM tables (ADR-004). Enum-valued columns are plain strings validated by services."""

import datetime as dt

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    false,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from mealie_manager.db.base import Base

DEFAULT_STAPLES_JSON = '["salt","pepper","black pepper","olive oil","vegetable oil","water"]'


class AppSettings(Base):
    """The single settings row (``id = 1``)."""

    __tablename__ = "app_settings"
    __table_args__ = (CheckConstraint("id = 1", name="ck_app_settings_single_row"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    admin_password_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    password_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    mealie_base_url: Mapped[str | None] = mapped_column(String, nullable=True)
    mealie_api_key_enc: Mapped[str | None] = mapped_column(String, nullable=True)
    no_repeat_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="14")
    suggestion_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    staples: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, server_default=text(f"'{DEFAULT_STAPLES_JSON}'")
    )
    tags_reread_done: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    nutrition_reread_done: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    start_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    days: Mapped[int] = mapped_column(Integer, nullable=False)
    people: Mapped[int] = mapped_column(Integer, nullable=False)
    meals: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    leftovers: Mapped[str] = mapped_column(String, nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="draft")
    exhaustive: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=true())
    mealie_list_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # Entries ({"id", "date", "meal"}) that match no slot any more and must still be deleted.
    stale_entry_ids: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'")
    )
    classification_failed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )
    ingredients_failed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=false()
    )
    discovery_status: Mapped[str | None] = mapped_column(String, nullable=True)
    # recipe ids that reached the plan's shopping list; never removed (ADR-018)
    listed_recipe_ids: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'")
    )
    preferences: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'")
    )
    reuse_existing: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())
    # The meals already in Mealie this plan counted: date, meal, recipe_id, name (ADR-032)
    counted_meals: Mapped[list[dict[str, str]]] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'")
    )


class PlanSlot(Base):
    __tablename__ = "plan_slots"
    __table_args__ = (UniqueConstraint("plan_id", "date", "meal", name="uq_plan_slots_day_meal"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    meal: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    mealie_recipe_id: Mapped[str | None] = mapped_column(String, nullable=True)
    recipe_name: Mapped[str | None] = mapped_column(String, nullable=True)
    leftover_of_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("plan_slots.id", ondelete="SET NULL"), nullable=True
    )
    save_status: Mapped[str] = mapped_column(String, nullable=False, server_default="pending")
    save_error: Mapped[str | None] = mapped_column(String, nullable=True)
    mealie_entry_id: Mapped[str | None] = mapped_column(String, nullable=True)


class Suggestion(Base):
    __tablename__ = "suggestions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id", ondelete="CASCADE"), nullable=False)
    url: Mapped[str] = mapped_column(String, nullable=False)
    domain: Mapped[str] = mapped_column(String, nullable=False)
    status: Mapped[str] = mapped_column(String, nullable=False, server_default="pending")
    title: Mapped[str] = mapped_column(String, nullable=False)
    servings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ingredients: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    target_slot_id: Mapped[int | None] = mapped_column(
        ForeignKey("plan_slots.id", ondelete="SET NULL"), nullable=True
    )
    placement: Mapped[str] = mapped_column(String, nullable=False, server_default="none")
    mealie_recipe_id: Mapped[str | None] = mapped_column(String, nullable=True)
    # set once Mealie returns the slug; the import is then done (ADR-018)
    imported_slug: Mapped[str | None] = mapped_column(String, nullable=True)
    readback_error: Mapped[str | None] = mapped_column(String, nullable=True)
    # known levels only: {"calorie": {"level": "low", "source": "mealie"}} (ADR-030)
    levels: Mapped[dict[str, dict[str, str]]] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'")
    )


class DeniedUrl(Base):
    __tablename__ = "denied_urls"

    url: Mapped[str] = mapped_column(String, primary_key=True)
    denied_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SiteRule(Base):
    """An always-allow or always-deny entry; the domain is stored normalised."""

    __tablename__ = "site_rules"

    domain: Mapped[str] = mapped_column(String, primary_key=True)
    rule: Mapped[str] = mapped_column(String, nullable=False)


class LlmProvider(Base):
    """The linked LLM provider; a NULL chosen model is picked the first time it is needed."""

    __tablename__ = "llm_providers"

    provider: Mapped[str] = mapped_column(String, primary_key=True)
    api_key_enc: Mapped[str] = mapped_column(String, nullable=False)
    chosen_model: Mapped[str | None] = mapped_column(String, nullable=True)


class RecipeCache(Base):
    __tablename__ = "recipe_cache"

    mealie_id: Mapped[str] = mapped_column(String, primary_key=True)
    slug: Mapped[str] = mapped_column(String, nullable=False)
    name: Mapped[str] = mapped_column(String, nullable=False)
    servings: Mapped[int | None] = mapped_column(Integer, nullable=True)
    org_url: Mapped[str | None] = mapped_column(String, nullable=True)
    date_updated: Mapped[str | None] = mapped_column(String, nullable=True)
    ingredient_keys: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, server_default=text("'[]'"))
    calorie_level: Mapped[str | None] = mapped_column(String, nullable=True)
    protein_level: Mapped[str | None] = mapped_column(String, nullable=True)


class RecipeAiLevels(Base):
    """The AI's level words for one Mealie recipe (ADR-029)."""

    __tablename__ = "recipe_ai_levels"

    mealie_id: Mapped[str] = mapped_column(String, primary_key=True)
    calorie: Mapped[str | None] = mapped_column(String, nullable=True)
    protein: Mapped[str | None] = mapped_column(String, nullable=True)
    cost: Mapped[str | None] = mapped_column(String, nullable=True)
    source_updated: Mapped[str | None] = mapped_column(String, nullable=True)
    classified_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RecipeClassification(Base):
    """AI labels for one Mealie recipe: the meals it fits (ADR-011)."""

    __tablename__ = "recipe_classifications"

    mealie_id: Mapped[str] = mapped_column(String, primary_key=True)
    meal_fit: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    source_updated: Mapped[str | None] = mapped_column(String, nullable=True)
    classified_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RecipeDishName(Base):
    """The AI's short dish name for one Mealie recipe title (ADR-020)."""

    __tablename__ = "recipe_dish_names"

    mealie_id: Mapped[str] = mapped_column(String, primary_key=True)
    dish_name: Mapped[str] = mapped_column(String, nullable=False)
    source_updated: Mapped[str | None] = mapped_column(String, nullable=True)
    classified_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class IngredientClassification(Base):
    """AI labels for one ingredient key: canonical name and perishability (ADR-011)."""

    __tablename__ = "ingredient_classifications"

    key: Mapped[str] = mapped_column(String, primary_key=True)
    canonical_name: Mapped[str] = mapped_column(String, nullable=False)
    perishable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    classified_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
