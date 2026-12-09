"""Usage errors of deploy/proxmox/create-lxc.sh exit 2 before any check of the machine (ADR-026)."""

from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import ROOT, run_script
from tests.fakes.fake_host import FakeHost

SCRIPT = ROOT / "deploy" / "proxmox" / "create-lxc.sh"


@pytest.mark.parametrize(
    "args",
    [
        ("--update", "--dry-run"),
        ("--cores",),
        ("--cores", "many"),
        ("--update", "5", "--port", "9"),
        ("--ip", "somewhere"),
    ],
)
def test_usage_errors_exit_2_with_the_usage(tmp_path: Path, args: tuple[str, ...]) -> None:
    host = FakeHost(tmp_path / "host")
    work = tmp_path / "work"
    work.mkdir()

    result = run_script(SCRIPT, *args, env=host.env(), cwd=work)

    assert result.returncode == 2
    assert "create-lxc.sh" in result.stderr
    for command in ("pct", "pveam", "pvesh"):
        assert host.calls(command) == []
