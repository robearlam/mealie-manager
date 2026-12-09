"""deploy/docker/deploy.sh beyond the PRD examples: health, usage errors, dry run (ADR-026)."""

import os
import shlex
import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import ROOT, run_script
from tests.fakes.fake_host import FakeHost

SCRIPT = ROOT / "deploy" / "docker" / "deploy.sh"


@pytest.fixture
def host(tmp_path: Path) -> FakeHost:
    return FakeHost(tmp_path / "host")


@pytest.fixture
def work(tmp_path: Path) -> Path:
    path = tmp_path / "work"
    path.mkdir()
    return path


class Stubs:
    """``curl`` and ``sleep`` that only record, so no test waits or reaches the network."""

    def __init__(self, root: Path) -> None:
        self.bin = root
        self.bin.mkdir()

    def add(self, command: str, *, exit_code: int = 0) -> None:
        log = shlex.quote(str(self.bin / f"{command}.log"))
        path = self.bin / command
        path.write_text(f'#!/bin/sh\necho "$*" >> {log}\nexit {exit_code}\n', encoding="utf-8")
        path.chmod(0o755)

    def calls(self, command: str) -> list[str]:
        log = self.bin / f"{command}.log"
        return log.read_text(encoding="utf-8").splitlines() if log.exists() else []

    def env(self, host: FakeHost, **extra: str) -> dict[str, str]:
        env = host.env(**extra)
        env["PATH"] = f"{self.bin}{os.pathsep}{env['PATH']}"
        return env


@pytest.fixture
def stubs(tmp_path: Path) -> Stubs:
    return Stubs(tmp_path / "stubs")


def _deploy(env: dict[str, str], work: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return run_script(SCRIPT, "--env-file", str(work / "mm.env"), *args, env=env, cwd=work)


def test_healthy_container_is_reported(host: FakeHost, work: Path, stubs: Stubs) -> None:
    stubs.add("curl")
    stubs.add("sleep")
    env = stubs.env(host, MM_DEPLOY_HEALTH_TIMEOUT="60")

    result = _deploy(env, work, "--port", "9000")

    assert result.returncode == 0, result.stderr
    assert "Mealie Manager is running at http://" in result.stdout
    assert ":9000\n" in result.stdout
    assert len(stubs.calls("curl")) == 1
    assert stubs.calls("curl")[0].endswith(" http://127.0.0.1:9000/healthz")
    assert stubs.calls("sleep") == []
    assert not any(call[0] == "logs" for call in host.calls("docker"))


def test_unhealthy_container_prints_the_logs_and_fails(
    host: FakeHost, work: Path, stubs: Stubs
) -> None:
    stubs.add("curl", exit_code=7)
    stubs.add("sleep")
    env = stubs.env(host, MM_DEPLOY_HEALTH_TIMEOUT="4")

    result = _deploy(env, work)

    assert result.returncode == 1
    assert (
        "Mealie Manager did not answer at http://127.0.0.1:8000/healthz within 4 seconds. "
        "Last 50 log lines:" in result.stderr
    )
    assert "is running at" not in result.stdout
    assert stubs.calls("sleep")
    assert set(stubs.calls("sleep")) == {"2"}
    assert 1 < len(stubs.calls("curl")) <= 3
    assert ["logs", "--tail", "50", "mealie-manager"] in host.calls("docker")


def test_missing_curl_stops_before_any_change(host: FakeHost, work: Path, tmp_path: Path) -> None:
    env = host.env_without_docker(MM_DEPLOY_HEALTH_TIMEOUT="60")
    only_docker = tmp_path / "only-docker"
    only_docker.mkdir()
    (only_docker / "docker").symlink_to(host.bin / "docker")
    env["PATH"] = f"{only_docker}{os.pathsep}{env['PATH']}"

    result = _deploy(env, work)

    assert result.returncode == 1
    assert "curl is needed for the health check and is not on the PATH." in result.stderr
    assert list(work.iterdir()) == []
    assert host.calls("docker") == []


@pytest.mark.parametrize(
    ("args", "option"),
    [(("--port",), "--port"), (("--name", "--dry-run"), "--name")],
)
def test_missing_option_value_is_a_usage_error(
    host: FakeHost, work: Path, args: tuple[str, ...], option: str
) -> None:
    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work, *args)

    assert result.returncode == 2
    assert f"Missing value for {option}." in result.stderr
    assert "Usage: deploy/docker/deploy.sh" in result.stderr
    assert host.calls("docker") == []
    assert list(work.iterdir()) == []


def test_non_numeric_health_timeout_is_a_usage_error(host: FakeHost, work: Path) -> None:
    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="soon"), work)

    assert result.returncode == 2
    assert "MM_DEPLOY_HEALTH_TIMEOUT" in result.stderr
    assert host.calls("docker") == []
    assert list(work.iterdir()) == []


def test_time_zone_defaults_to_etc_timezone_else_utc(host: FakeHost, work: Path) -> None:
    source = Path("/etc/timezone")
    lines = source.read_text(encoding="utf-8").splitlines() if source.is_file() else []
    expected = lines[0].strip() if lines and lines[0].strip() else "UTC"

    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work)

    assert result.returncode == 0, result.stderr
    assert f"TZ={expected}" in (work / "mm.env").read_text(encoding="utf-8").splitlines()


def _seed_container(host: FakeHost) -> None:
    (host.state / "containers.json").write_text('["mealie-manager"]', encoding="utf-8")


def _containers(host: FakeHost) -> str:
    return (host.state / "containers.json").read_text(encoding="utf-8")


@pytest.mark.parametrize("value", ["80OO", "127.0.0.1:9000", "0", "65536", "-1", "123456"])
def test_bad_port_is_a_usage_error(host: FakeHost, work: Path, value: str) -> None:
    env = host.env_without_docker(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = _deploy(env, work, "--port", value)

    assert result.returncode == 2
    assert "--port" in result.stderr
    assert value in result.stderr
    assert "Usage: deploy/docker/deploy.sh" in result.stderr
    assert list(work.iterdir()) == []
    assert host.calls("docker") == []


def test_leading_zero_port_is_read_as_decimal(host: FakeHost, work: Path) -> None:
    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work, "--port", "0080", "--dry-run")

    assert result.returncode == 0, result.stderr
    assert " -p 80:8000 " in result.stdout


@pytest.mark.parametrize("value", ["data/x", "./data", "~/x"])
def test_bad_volume_is_a_usage_error(host: FakeHost, work: Path, value: str) -> None:
    env = host.env_without_docker(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = _deploy(env, work, "--volume", value)

    assert result.returncode == 2
    assert "--volume" in result.stderr
    assert value in result.stderr
    assert "Usage: deploy/docker/deploy.sh" in result.stderr
    assert list(work.iterdir()) == []
    assert host.calls("docker") == []


def test_volume_name_is_still_accepted(host: FakeHost, work: Path) -> None:
    result = _deploy(
        host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work, "--volume", "mealie-manager-data", "--dry-run"
    )

    assert result.returncode == 0, result.stderr
    assert "-v mealie-manager-data:/data" in result.stdout


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize("kind", ["directory", "dangling-symlink"])
def test_unreadable_env_file_stops_before_any_change(
    host: FakeHost, work: Path, kind: str, dry_run: bool
) -> None:
    _seed_container(host)
    bad = work / "bad.env"
    if kind == "directory":
        bad.mkdir()
    else:
        bad.symlink_to(work / "nowhere")
    args = ["--env-file", str(bad), *(["--dry-run"] if dry_run else [])]

    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work, *args)

    assert result.returncode == 1
    assert str(bad) in result.stderr
    assert "Usage:" not in result.stderr
    verbs = {call[0] for call in host.calls("docker")}
    assert verbs.isdisjoint({"pull", "build", "stop", "rm", "run"})
    assert _containers(host) == '["mealie-manager"]'


def test_image_with_build_prints_a_note(host: FakeHost, work: Path) -> None:
    env = host.env(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = _deploy(env, work, "--image", "x", "--build", "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "--image is ignored" in result.stderr
    assert "+ docker build --build-arg APP_VERSION=" in result.stdout
    assert " -t mealie-manager:local " in result.stdout


def test_build_without_the_version_helper_uses_version_zero(host: FakeHost, tmp_path: Path) -> None:
    folder = tmp_path / "bare" / "deploy" / "docker"
    folder.mkdir(parents=True)
    script = folder / "deploy.sh"
    script.write_bytes(SCRIPT.read_bytes())
    script.chmod(0o755)
    work = tmp_path / "bare-work"
    work.mkdir()
    env = host.env(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = run_script(
        script, "--env-file", str(work / "mm.env"), "--dry-run", "--build", env=env, cwd=work
    )

    assert result.returncode == 0, result.stderr
    assert "+ docker build --build-arg APP_VERSION=0.0.0 -t mealie-manager:local " in result.stdout


@pytest.mark.parametrize("args", [("--build",), ("--image", "x")])
def test_build_or_image_alone_prints_no_note(
    host: FakeHost, work: Path, args: tuple[str, ...]
) -> None:
    result = _deploy(host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), work, *args, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "ignored" not in result.stderr


def test_dockerignore_lists_the_env_file() -> None:
    lines = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert "mealie-manager.env" in lines


def test_dry_run_host_path_creates_nothing(host: FakeHost, work: Path, stubs: Stubs) -> None:
    stubs.add("curl")
    env = stubs.env(host)
    env.pop("MM_DEPLOY_HEALTH_TIMEOUT", None)
    data = work / "data"

    result = _deploy(env, work, "--dry-run", "--volume", str(data))

    assert result.returncode == 0, result.stderr
    commands = [line for line in result.stdout.splitlines() if line.startswith("+ ")]
    assert any(line.endswith(f"mkdir -p {data}") for line in commands)
    assert any(line.endswith(f"chown 10001:10001 {data}") for line in commands)
    assert any(line.startswith("+ curl ") for line in commands)
    assert "is running at" not in result.stdout
    assert list(work.iterdir()) == []
    assert host.calls("chown") == []
    assert host.calls("sudo") == []
    assert host.calls("docker") == []
    assert stubs.calls("curl") == []
