"""Running and linting the deployment scripts (ADR-026)."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def run_script(
    script: Path, *args: str, env: dict[str, str], cwd: Path
) -> subprocess.CompletedProcess[str]:
    """Run ``bash script args``; a script that waits for something fails the test."""
    bash = shutil.which("bash")
    assert bash is not None
    return subprocess.run(  # noqa: S603  # the project's own script
        [bash, str(script), *args],
        env=env,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def assert_bash_syntax(script: Path) -> None:
    bash = shutil.which("bash")
    assert bash is not None
    assert script.is_file(), f"{script} is missing"
    result = subprocess.run(  # noqa: S603  # the project's own script
        [bash, "-n", str(script)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stderr


def assert_shellcheck_clean(script: Path) -> None:
    """Skip only when the ``shellcheck-py`` binary cannot start; a missing one fails."""
    assert script.is_file(), f"{script} is missing"
    binary = Path(sys.executable).parent / "shellcheck"
    assert binary.exists(), "shellcheck is not installed: shellcheck-py is a dev dependency"
    try:
        started = subprocess.run(  # noqa: S603  # the locked dev dependency
            [str(binary), "--version"], capture_output=True, check=False
        )
    except OSError as exc:
        pytest.skip(f"shellcheck cannot start: {exc}")
    if started.returncode != 0:
        pytest.skip(f"shellcheck cannot start: exit {started.returncode}")
    result = subprocess.run(  # noqa: S603  # the locked dev dependency
        [str(binary), str(script)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == ""
