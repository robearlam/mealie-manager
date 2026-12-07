"""PRD 009 feature 2: the stack declares what the sandbox must reach."""

import tomllib
from pathlib import Path

import pytest

STACK = Path(__file__).parents[2] / "factory" / "stack.toml"


@pytest.mark.skip(reason="pending: F57 sandbox hosts")
def test_f57_stack_declares_the_sandbox_hosts() -> None:
    """PRD 009 F2: factory/stack.toml has domains = ["pypi.org", "files.pythonhosted.org",
    "cdn.playwright.dev", "playwright.download.prss.microsoft.com"] under [sandbox]."""
    sandbox = tomllib.loads(STACK.read_text(encoding="utf-8"))["sandbox"]

    assert sandbox["domains"] == [
        "pypi.org",
        "files.pythonhosted.org",
        "cdn.playwright.dev",
        "playwright.download.prss.microsoft.com",
    ]
    assert "readable" not in sandbox
