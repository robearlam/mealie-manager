from pathlib import Path

import pytest

from mealie_manager.config import ConfigError, Settings, load_settings

VAR = "MEALIE_MANAGER_SECRET_KEY"


def test_missing_secret_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VAR, raising=False)
    with pytest.raises(ConfigError) as info:
        load_settings()
    message = str(info.value)
    assert VAR in message
    assert "32" in message
    assert "encrypts" in message


def test_empty_secret_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR, "")
    with pytest.raises(ConfigError):
        load_settings()


def test_31_character_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR, "x" * 31)
    with pytest.raises(ConfigError):
        load_settings()


def test_32_character_key_is_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR, "x" * 32)
    assert load_settings().secret_key == "x" * 32


def test_data_dir_defaults_and_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VAR, "x" * 32)
    monkeypatch.delenv("MEALIE_MANAGER_DATA_DIR", raising=False)
    assert Settings().data_dir == Path("/data")
    monkeypatch.setenv("MEALIE_MANAGER_DATA_DIR", "/tmp/elsewhere")  # noqa: S108
    assert Settings().data_dir == Path("/tmp/elsewhere")  # noqa: S108
