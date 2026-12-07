"""PRD 010 feature 1: pytest skips .env files."""

import shlex
import tomllib
from pathlib import Path

PYPROJECT = Path(__file__).parents[2] / "pyproject.toml"


def test_f58_pytest_addopts_ignores_env_files() -> None:
    """PRD 010 F1: "A unit test reads pyproject.toml and checks that addopts includes
    --ignore-glob=.env*." """
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))

    addopts = shlex.split(config["tool"]["pytest"]["ini_options"]["addopts"])

    assert "--ignore-glob=.env*" in addopts
