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
    "llm_providers": {"provider", "api_key_enc", "model"},
    "app_settings": {
        "id",
        "admin_password_hash",
        "password_version",
        "mealie_base_url",
        "mealie_api_key_enc",
        "active_provider",
        "no_repeat_days",
        "suggestion_count",
        "staples",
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
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0006"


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
        assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0006"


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
        row = conn.execute(text("SELECT provider, api_key_enc, model FROM llm_providers")).one()
        assert tuple(row) == ("openai", "x", None)
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text("INSERT INTO llm_providers (provider, api_key_enc) VALUES ('openai', 'y')")
        )


def test_foreign_key_check_is_clean(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
