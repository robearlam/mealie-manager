"""The stand-in host behaves as the deployment-script tests assume (ADR-026)."""

import shutil
import subprocess
from pathlib import Path

from tests.fakes.fake_host import HOST_TIMEZONE, SHORT_SHA, FakeHost


def _run(env: dict[str, str], *command: str) -> subprocess.CompletedProcess[str]:
    program = shutil.which(command[0], path=env["PATH"])
    assert program is not None
    return subprocess.run(  # noqa: S603  # the stub this test just wrote
        [program, *command[1:]], env=env, capture_output=True, text=True, check=False
    )


def test_docker_keeps_the_containers_it_runs_and_logs_each_call(tmp_path: Path) -> None:
    host = FakeHost(tmp_path / "host")
    env = host.env()

    assert _run(env, "docker", "container", "inspect", "mm").returncode == 1
    assert _run(env, "docker", "run", "-d", "--name", "mm", "image").returncode == 0
    assert _run(env, "docker", "run", "-d", "--name", "mm", "image").returncode == 125
    assert _run(env, "docker", "inspect", "mm").returncode == 0
    assert _run(env, "docker", "ps", "-a", "--format", "{{.Names}}").stdout == "mm\n"
    assert _run(env, "docker", "ps", "-aq", "--filter", "name=^/mm$").stdout.strip()
    assert _run(env, "docker", "stop", "mm").returncode == 0
    assert _run(env, "docker", "rm", "mm").returncode == 0
    assert _run(env, "docker", "inspect", "mm").returncode == 1
    assert ["stop", "mm"] in host.calls("docker")


def test_lookups_answer_and_proxmox_commands_fail(tmp_path: Path) -> None:
    host = FakeHost(tmp_path / "host", dirty=True)
    env = host.env()

    assert _run(env, "git", "-C", str(tmp_path), "rev-parse", "--short", "HEAD").stdout == (
        f"{SHORT_SHA}\n"
    )
    assert _run(env, "git", "status", "--porcelain").stdout != ""
    assert _run(env, "timedatectl", "show").stdout == f"{HOST_TIMEZONE}\n"
    assert _run(env, "sudo", "chown", "10001:10001", "x").returncode == 0
    assert host.calls("chown") == [["10001:10001", "x"]]
    assert _run(env, "pct", "status", "100").returncode != 0


def test_a_path_without_docker_still_has_bash(tmp_path: Path) -> None:
    env = FakeHost(tmp_path / "host").env_without_docker()

    assert shutil.which("docker", path=env["PATH"]) is None
    assert shutil.which("bash", path=env["PATH"]) is not None
