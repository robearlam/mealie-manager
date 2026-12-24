"""PRD 011 feature 2: deploy/docker/deploy.sh creates or upgrades a container (ADR-026)."""

import re
import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import (
    ROOT,
    assert_bash_syntax,
    assert_shellcheck_clean,
    run_script,
)
from tests.fakes.fake_host import FakeHost

SCRIPT = ROOT / "deploy" / "docker" / "deploy.sh"
IMAGE = "ghcr.io/robearlam/mealie-manager:latest"
OPTIONS = (
    "--image",
    "--build",
    "--name",
    "--port",
    "--volume",
    "--env-file",
    "--tz",
    "--dry-run",
    "--help",
)


@pytest.fixture
def host(tmp_path: Path) -> FakeHost:
    return FakeHost(tmp_path / "host")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


def _deploy(host: FakeHost, work: Path, *args: str) -> subprocess.CompletedProcess[str]:
    # Every run sets the override, so none waits for a health check.
    env = host.env(MM_DEPLOY_HEALTH_TIMEOUT="0")
    return run_script(SCRIPT, *args, env=env, cwd=work)


def _commands(result: subprocess.CompletedProcess[str]) -> list[str]:
    return [line for line in result.stdout.splitlines() if line.startswith("+ ")]


def test_f60_script_passes_bash_syntax_check() -> None:
    """PRD 011 F2: "bash -n passes"."""
    assert_bash_syntax(SCRIPT)


def test_f60_script_passes_shellcheck() -> None:
    """PRD 011 F2: "shellcheck reports nothing"."""
    assert_shellcheck_clean(SCRIPT)


def test_f60_help_prints_the_usage(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "--help prints the usage above and exits 0"."""
    result = _deploy(host, work, "--help")

    assert result.returncode == 0
    assert "deploy.sh" in result.stdout
    for option in OPTIONS:
        assert option in result.stdout
    assert host.calls("docker") == []


def test_f60_unknown_option_prints_the_usage_to_stderr(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "An unknown option prints the usage to stderr and exits 2"."""
    result = _deploy(host, work, "--nope")

    assert result.returncode == 2
    assert "deploy.sh" in result.stderr
    assert "--env-file" in result.stderr
    assert host.calls("docker") == []


def test_f60_missing_docker_is_reported(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "else it exits 1 with Docker is not installed or not on the PATH."."""
    env = host.env_without_docker(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = run_script(SCRIPT, env=env, cwd=work)

    assert result.returncode == 1
    assert "Docker is not installed or not on the PATH." in result.stdout + result.stderr
    assert list(work.iterdir()) == []


def test_f60_second_run_upgrades_and_keeps_the_env_file(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "a second run leaves the file byte-for-byte the same"; "If a container with
    that name exists, it stops and removes it. The data volume stays." """
    env_file = work / "mm.env"
    first = _deploy(host, work, "--env-file", str(env_file), "--tz", "Europe/London")
    assert first.returncode == 0, first.stderr
    before = env_file.read_bytes()

    second = _deploy(host, work, "--env-file", str(env_file), "--tz", "Asia/Tokyo")

    assert second.returncode == 0, second.stderr
    assert env_file.read_bytes() == before
    verbs = [call[0] for call in host.calls("docker")]
    assert verbs.count("run") == 2
    assert "stop" in verbs
    assert "rm" in verbs
    assert "volume" not in verbs
    assert not any("-v" in call for call in host.calls("docker") if call[0] == "rm")


def test_f60_never_prints_the_secret_key(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "the key appears nowhere in the script's output"."""
    env_file = work / "mm.env"

    results = [_deploy(host, work, "--env-file", str(env_file)) for _ in range(2)]

    key = re.search(r"^MEALIE_MANAGER_SECRET_KEY=(\S+)$", env_file.read_text("utf-8"), re.M)
    assert key is not None
    for result in results:
        assert result.returncode == 0, result.stderr
        assert key.group(1) not in result.stdout + result.stderr
    assert not any(key.group(1) in word for call in host.calls("docker") for word in call)


def test_f60_host_path_volume_is_created_and_owned_by_the_app_user(
    host: FakeHost, work: Path
) -> None:
    """PRD 011 F2: "If --volume is a host path, the script creates the folder when it's missing
    and runs chown 10001:10001 on it"."""
    data = work / "data"

    result = _deploy(host, work, "--env-file", str(work / "mm.env"), "--volume", str(data))

    assert result.returncode == 0, result.stderr
    assert data.is_dir()
    assert host.calls("chown") == [["10001:10001", str(data)]]
    runs = [call for call in host.calls("docker") if call[:1] == ["run"]]
    assert f"{data}:/data" in runs[0]
