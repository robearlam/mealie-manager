import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from mealie_manager.db.base import Base
from mealie_manager.db.session import alembic_config, make_engine, run_migrations

EXPECTED = {
    "site_rules": {"domain", "rule"},
    "llm_providers": {"provider", "api_key_enc", "chosen_model"},
    "recipe_classifications": {"mealie_id", "meal_fit", "source_updated", "classified_at"},
    "recipe_dish_names": {"mealie_id", "dish_name", "source_updated", "classified_at"},
    "ingredient_classifications": {"key", "canonical_name", "perishable", "classified_at"},
    "app_settings": {
        "id",
        "admin_password_hash",
        "password_version",
        "mealie_base_url",
        "mealie_api_key_enc",
        "no_repeat_days",
        "suggestion_count",
        "staples",
        "tags_reread_done",
        "nutrition_reread_done",
    },
    "recipe_ai_levels": {
        "mealie_id",
        "calorie",
        "protein",
        "cost",
        "source_updated",
        "classified_at",
    },
    "plans": {
        "id",
        "created_at",
        "start_date",
        "days",
        "people",
        "meals",
        "leftovers",
        "seed",
        "status",
        "exhaustive",
        "mealie_list_id",
        "stale_entry_ids",
        "classification_failed",
        "ingredients_failed",
        "discovery_status",
        "listed_recipe_ids",
        "preferences",
        "reuse_existing",
        "counted_meals",
    },
    "plan_slots": {
        "id",
        "plan_id",
        "date",
        "meal",
        "kind",
        "mealie_recipe_id",
        "recipe_name",
        "leftover_of_slot_id",
        "save_status",
        "save_error",
        "mealie_entry_id",
    },
    "suggestions": {
        "id",
        "plan_id",
        "url",
        "domain",
        "status",
        "title",
        "servings",
        "ingredients",
        "target_slot_id",
        "placement",
        "mealie_recipe_id",
        "imported_slug",
        "readback_error",
        "levels",
    },
    "denied_urls": {"url", "denied_at"},
    "recipe_cache": {
        "mealie_id",
        "slug",
        "name",
        "servings",
        "org_url",
        "date_updated",
        "ingredient_keys",
        "tags",
        "calorie_level",
        "protein_level",
    },
}


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "test.db"
    run_migrations(path)
    return path


def test_upgrade_creates_expected_tables_and_columns(db_path: Path) -> None:
    inspector = inspect(create_engine(f"sqlite:///{db_path}"))
    tables = set(inspector.get_table_names()) - {"alembic_version"}
    assert tables == set(EXPECTED)
    for table, columns in EXPECTED.items():
        assert {c["name"] for c in inspector.get_columns(table)} == columns


def test_app_settings_single_row_with_defaults(db_path: Path) -> None:
    engine = make_engine(db_path)
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT * FROM app_settings")).mappings().all()
        assert len(rows) == 1
        row = rows[0]
        assert row["id"] == 1
        assert row["admin_password_hash"] is None
        assert row["password_version"] == 1
        assert row["no_repeat_days"] == 14
        assert row["suggestion_count"] == 3
        assert not row["tags_reread_done"]
        assert row["staples"] == (
            '["salt","pepper","black pepper","olive oil","vegetable oil","water"]'
        )
        with pytest.raises(IntegrityError):
            conn.execute(text("INSERT INTO app_settings (id) VALUES (2)"))


def test_no_autogenerate_diff(db_path: Path) -> None:
    engine = create_engine(f"sqlite:///{db_path}")
    with engine.connect() as conn:
        context = MigrationContext.configure(conn)
        assert compare_metadata(context, Base.metadata) == []


def test_slot_unique_constraint_and_cascade(db_path: Path) -> None:
    engine = make_engine(db_path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
        insert = text(
            "INSERT INTO plan_slots (plan_id, date, meal, kind) VALUES (1, :d, 'dinner', 'empty')"
        )
        conn.execute(insert, {"d": date(2026, 12, 1)})
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(insert, {"d": date(2026, 12, 1)})
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM plans WHERE id = 1"))
        assert conn.execute(text("SELECT count(*) FROM plan_slots")).scalar_one() == 0


def test_existing_plans_read_as_exhaustive_after_0002(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0001")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT exhaustive FROM plans")).scalar_one() == 1
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0015"


def test_m1_saved_plan_survives_0004(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0003")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed,"
                " status) VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]',"
                " 'none', 1, 'saved')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO plan_slots (plan_id, date, meal, kind, save_status)"
                " VALUES (1, '2026-12-01', 'dinner', 'recipe', 'saved')"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT status FROM plans")).scalar_one() == "saved"
        assert conn.execute(text("SELECT save_status FROM plan_slots")).scalar_one() == "saved"
        assert conn.execute(text("SELECT count(*) FROM suggestions")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM site_rules")).scalar_one() == 0
        assert conn.execute(text("SELECT count(*) FROM llm_providers")).scalar_one() == 0
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0015"


def test_existing_saved_plans_get_empty_tracking_after_0003(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0002")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed,"
                " status) VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]',"
                " 'none', 1, 'saved')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO plan_slots (plan_id, date, meal, kind, save_status)"
                " VALUES (1, '2026-12-01', 'dinner', 'recipe', 'saved')"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        plan = conn.execute(text("SELECT mealie_list_id, stale_entry_ids FROM plans")).one()
        assert plan.mealie_list_id is None
        assert plan.stale_entry_ids == "[]"
        slot = conn.execute(text("SELECT mealie_entry_id, save_status FROM plan_slots")).one()
        assert (slot.mealie_entry_id, slot.save_status) == (None, "saved")


def test_llm_provider_row_roundtrip(db_path: Path) -> None:
    engine = make_engine(db_path)
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO llm_providers (provider, api_key_enc) VALUES ('openai', 'x')")
        )
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT provider, api_key_enc, chosen_model FROM llm_providers")
        ).one()
        assert tuple(row) == ("openai", "x", None)
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text("INSERT INTO llm_providers (provider, api_key_enc) VALUES ('openai', 'y')")
        )


def _db_at_0006(path: Path, providers: list[str], active: str | None) -> None:
    command.upgrade(alembic_config(path), "0006")
    engine = make_engine(path)
    with engine.begin() as conn:
        for name in providers:
            conn.execute(
                text(
                    "INSERT INTO llm_providers (provider, api_key_enc, model) VALUES (:n, 'k', 'm')"
                ),
                {"n": name},
            )
        conn.execute(text("UPDATE app_settings SET active_provider = :a"), {"a": active})


def _providers_after_upgrade(path: Path) -> list[tuple[str, str | None]]:
    run_migrations(path)
    with make_engine(path).connect() as conn:
        rows = conn.execute(
            text("SELECT provider, chosen_model FROM llm_providers ORDER BY provider")
        ).all()
    return [(row[0], row[1]) for row in rows]


def test_0007_keeps_only_the_active_provider_with_no_chosen_model(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _db_at_0006(path, ["anthropic", "openai"], active="openai")
    assert _providers_after_upgrade(path) == [("openai", None)]
    inspector = inspect(create_engine(f"sqlite:///{path}"))
    assert "active_provider" not in {c["name"] for c in inspector.get_columns("app_settings")}
    assert "model" not in {c["name"] for c in inspector.get_columns("llm_providers")}


def test_0007_keeps_a_lone_provider_when_none_is_active(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _db_at_0006(path, ["gemini"], active=None)
    assert _providers_after_upgrade(path) == [("gemini", None)]


def test_0007_drops_all_providers_when_several_and_none_active(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _db_at_0006(path, ["anthropic", "openai"], active=None)
    assert _providers_after_upgrade(path) == []


def test_0007_keeps_the_settings_row_constraints(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    _db_at_0006(path, [], active=None)
    run_migrations(path)
    with make_engine(path).connect() as conn:
        assert conn.execute(text("SELECT no_repeat_days FROM app_settings")).scalar_one() == 14
        with pytest.raises(IntegrityError):
            conn.execute(text("INSERT INTO app_settings (id) VALUES (2)"))


def test_0008_adds_the_flag_false_and_keeps_settings(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0007")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(text("UPDATE app_settings SET no_repeat_days = 30"))
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT no_repeat_days, tags_reread_done FROM app_settings")).one()
        assert (row.no_repeat_days, row.tags_reread_done) == (30, 0)
        with pytest.raises(IntegrityError):
            conn.execute(text("INSERT INTO app_settings (id) VALUES (2)"))


def test_0009_keeps_plans_and_adds_the_new_columns_empty(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0008")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT days, ingredients_failed, discovery_status FROM plans")
        ).one()
        assert tuple(row) == (1, 0, None)
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0015"


def test_0010_keeps_suggestions_and_adds_empty_columns(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0009")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO suggestions (plan_id, url, domain, status, title, ingredients,"
                " placement) VALUES (1, 'https://example.com/r', 'example.com', 'pending',"
                " 'Stew', '[\"beef\"]', 'fill')"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT url, status, title, imported_slug, readback_error FROM suggestions")
        ).one()
        assert tuple(row) == ("https://example.com/r", "pending", "Stew", None, None)
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0015"


def test_0011_backfills_the_recipes_of_plans_with_a_list(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0010")
    engine = make_engine(path)
    # (plan, day, kind, recipe id, save status)
    slots = [
        (1, 1, "recipe", "A", "saved"),
        (1, 2, "recipe", "A", "saved"),
        (1, 3, "recipe", "B", "saved"),
        (1, 4, "recipe", "C", "failed"),
        (1, 5, "recipe", "D", "pending"),
        (1, 6, "leftover", "E", "saved"),
        (1, 7, "empty", None, "pending"),
        (2, 1, "recipe", "F", "saved"),
    ]
    with engine.begin() as conn:
        for list_id in ("list-1", None, "list-3"):
            conn.execute(
                text(
                    "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers,"
                    " seed, mealie_list_id) VALUES ('2026-11-30 00:00:00', '2026-12-01', 7, 2,"
                    " '[\"dinner\"]', 'none', 1, :list_id)"
                ),
                {"list_id": list_id},
            )
        for plan, day, kind, recipe, status in slots:
            conn.execute(
                text(
                    "INSERT INTO plan_slots (plan_id, date, meal, kind, mealie_recipe_id,"
                    " save_status) VALUES (:p, :d, 'dinner', :k, :r, :s)"
                ),
                {"p": plan, "d": date(2026, 12, day), "k": kind, "r": recipe, "s": status},
            )
    run_migrations(path)
    with engine.connect() as conn:
        plans = conn.execute(
            text("SELECT mealie_list_id, listed_recipe_ids FROM plans ORDER BY id")
        ).all()
        assert [(p.mealie_list_id, json.loads(p.listed_recipe_ids)) for p in plans] == [
            ("list-1", ["A", "B"]),
            (None, []),
            ("list-3", []),
        ]
        assert conn.execute(text("SELECT count(*) FROM plan_slots")).scalar_one() == len(slots)


def test_0012_adds_an_empty_dish_name_table_and_keeps_labels(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0011")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO recipe_classifications (mealie_id, meal_fit, source_updated,"
                " classified_at) VALUES ('r1', '[\"dinner\"]', 'u1', '2026-11-30 00:00:00')"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT mealie_id, meal_fit, source_updated FROM recipe_classifications")
        ).one()
        assert tuple(row) == ("r1", '["dinner"]', "u1")
        assert conn.execute(text("SELECT count(*) FROM recipe_dish_names")).scalar_one() == 0
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0015"


def test_0013_keeps_data_and_adds_levels_and_preferences_empty(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0012")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO recipe_cache (mealie_id, slug, name, ingredient_keys)"
                " VALUES ('r1', 'soup', 'Soup', '[\"leek\"]')"
            )
        )
        conn.execute(text("UPDATE app_settings SET no_repeat_days = 30"))
    run_migrations(path)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT preferences FROM plans")).scalar_one() == "[]"
        row = conn.execute(
            text("SELECT name, calorie_level, protein_level FROM recipe_cache")
        ).one()
        assert tuple(row) == ("Soup", None, None)
        settings = conn.execute(
            text("SELECT no_repeat_days, nutrition_reread_done FROM app_settings")
        ).one()
        assert tuple(settings) == (30, 0)
        assert conn.execute(text("SELECT count(*) FROM recipe_ai_levels")).scalar_one() == 0
        with pytest.raises(IntegrityError):
            conn.execute(text("INSERT INTO app_settings (id) VALUES (2)"))


def test_0014_gives_existing_suggestions_empty_levels(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0013")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
        conn.execute(
            text(
                "INSERT INTO suggestions (plan_id, url, domain, status, title, ingredients,"
                " placement) VALUES (1, 'https://example.com/r', 'example.com', 'pending',"
                " 'Stew', '[\"beef\"]', 'fill')"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT title, levels FROM suggestions")).one()
        assert tuple(row) == ("Stew", "{}")


def test_0015_leaves_existing_plans_with_nothing_counted(tmp_path: Path) -> None:
    path = tmp_path / "old.db"
    command.upgrade(alembic_config(path), "0014")
    engine = make_engine(path)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO plans (created_at, start_date, days, people, meals, leftovers, seed)"
                " VALUES ('2026-11-30 00:00:00', '2026-12-01', 1, 2, '[\"dinner\"]', 'none', 1)"
            )
        )
    run_migrations(path)
    with engine.connect() as conn:
        row = conn.execute(text("SELECT reuse_existing, counted_meals FROM plans")).one()
        assert tuple(row) == (0, "[]")


def test_foreign_key_check_is_clean(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
