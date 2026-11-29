"""Decide whether contract tests run, skip or fail, from the environment."""

from collections.abc import Mapping
from typing import Literal

Gate = Literal["run", "skip", "fail"]


def contract_gate(env: Mapping[str, str]) -> Gate:
    """Run when ``MEALIE_TEST_URL`` is set; otherwise fail if ``MEALIE_TEST_REQUIRED=1``."""
    if env.get("MEALIE_TEST_URL"):
        return "run"
    return "fail" if env.get("MEALIE_TEST_REQUIRED") == "1" else "skip"
