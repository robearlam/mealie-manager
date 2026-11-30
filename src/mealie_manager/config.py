"""Environment configuration (``MEALIE_MANAGER_`` prefix)."""

from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-4-5"
DEFAULT_OPENAI_MODEL = "gpt-5"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_MODELS: Mapping[str, str] = {
    "anthropic": DEFAULT_ANTHROPIC_MODEL,
    "openai": DEFAULT_OPENAI_MODEL,
    "gemini": DEFAULT_GEMINI_MODEL,
}

MIN_SECRET_KEY_LENGTH = 32
SECRET_KEY_VARIABLE = "MEALIE_MANAGER_SECRET_KEY"  # noqa: S105 - variable name, not a secret


class ConfigError(Exception):
    """The environment configuration is unusable; the app refuses to start."""


class Settings(BaseSettings):
    """Process configuration. Everything else lives in SQLite settings."""

    model_config = SettingsConfigDict(env_prefix="MEALIE_MANAGER_", extra="ignore")

    secret_key: Annotated[str, Field(min_length=MIN_SECRET_KEY_LENGTH)]
    data_dir: Path = Path("/data")

    def __init__(self, **values: Any) -> None:  # mirrors BaseSettings.__init__
        """Validate, turning pydantic's error into one readable ``ConfigError``."""
        try:
            super().__init__(**values)
        except ValidationError as exc:
            raise ConfigError(_describe(exc)) from exc


def _describe(exc: ValidationError) -> str:
    fields = {str(error["loc"][0]) for error in exc.errors() if error["loc"]}
    if "secret_key" in fields:
        return (
            f"{SECRET_KEY_VARIABLE} is missing or too short. It encrypts stored API keys and "
            f"signs sessions, so it must be set to a string of at least "
            f"{MIN_SECRET_KEY_LENGTH} characters."
        )
    return f"Invalid configuration: {', '.join(sorted(fields))}"


def load_settings() -> Settings:
    """Load settings from the environment, raising ``ConfigError`` when invalid."""
    return Settings()
