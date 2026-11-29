from pathlib import Path

import pytest
from fastapi import FastAPI
from sqlalchemy import text

from mealie_manager.config import ConfigError, Settings
from mealie_manager.main import create_app

VAR = "MEALIE_MANAGER_SECRET_KEY"


def test_create_app_without_key_raises_config_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VAR, raising=False)
    with pytest.raises(ConfigError, match=VAR):
        create_app()


def test_create_app_with_short_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR, "short")
    with pytest.raises(ConfigError, match="32"):
        create_app()


def test_create_app_reads_settings_from_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MEALIE_MANAGER_DATA_DIR", str(tmp_path / "envdata"))
    create_app()
    assert (tmp_path / "envdata" / "mealie-manager.db").exists()


def test_create_app_migrates_and_sets_pragmas(tmp_path: Path, secret_key: str) -> None:
    data_dir = tmp_path / "missing" / "data"
    app = create_app(Settings(secret_key=secret_key, data_dir=data_dir))
    assert (data_dir / "mealie-manager.db").exists()
    with app.state.session_factory() as session:
        tables = {
            row[0]
            for row in session.execute(text("SELECT name FROM sqlite_master WHERE type='table'"))
        }
        assert {"app_settings", "plans", "plan_slots", "recipe_cache"} <= tables
        assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1
        assert session.execute(text("PRAGMA journal_mode")).scalar_one() == "wal"


def test_fixture_app_holds_overrides(app: FastAPI) -> None:
    assert app.state.clock.today().isoformat() == "2026-11-30"
    assert app.state.mealie_transport is not None
