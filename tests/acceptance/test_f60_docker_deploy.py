"""PRD 011 feature 2: deploy/docker/deploy.sh creates or upgrades a container (ADR-026)."""

import re
import stat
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


def _run_line(name: str, port: str, volume: str, env_file: Path, image: str) -> str:
    return (
        f"+ docker run -d --name {name} --restart unless-stopped -p {port}:8000 "
        f"-v {volume}:/data --env-file {env_file} {image}"
    )


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_script_passes_bash_syntax_check() -> None:
    """PRD 011 F2: "bash -n passes"."""
    assert_bash_syntax(SCRIPT)


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_script_passes_shellcheck() -> None:
    """PRD 011 F2: "shellcheck reports nothing"."""
    assert_shellcheck_clean(SCRIPT)


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_help_prints_the_usage(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "--help prints the usage above and exits 0"."""
    result = _deploy(host, work, "--help")

    assert result.returncode == 0
    assert "deploy.sh" in result.stdout
    for option in OPTIONS:
        assert option in result.stdout
    assert host.calls("docker") == []


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_unknown_option_prints_the_usage_to_stderr(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "An unknown option prints the usage to stderr and exits 2"."""
    result = _deploy(host, work, "--nope")

    assert result.returncode == 2
    assert "deploy.sh" in result.stderr
    assert "--env-file" in result.stderr
    assert host.calls("docker") == []


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_missing_docker_is_reported(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "else it exits 1 with Docker is not installed or not on the PATH."."""
    env = host.env_without_docker(MM_DEPLOY_HEALTH_TIMEOUT="0")

    result = run_script(SCRIPT, env=env, cwd=work)

    assert result.returncode == 1
    assert "Docker is not installed or not on the PATH." in result.stdout + result.stderr
    assert list(work.iterdir()) == []


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_dry_run_prints_the_commands_and_creates_nothing(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "With --dry-run --env-file <tmp>/x.env and no env file there, the output
    contains" the pull and run lines, and "nothing is created at <tmp>/x.env"."""
    env_file = work / "x.env"

    result = _deploy(host, work, "--dry-run", "--env-file", str(env_file))

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    pull = commands.index(f"+ docker pull {IMAGE}")
    stop = commands.index("+ docker stop mealie-manager")
    run = commands.index(
        _run_line("mealie-manager", "8000", "mealie-manager-data", env_file, IMAGE)
    )
    assert pull < stop < run
    assert any(line.startswith("+ docker rm ") for line in commands[stop:run])
    assert not env_file.exists()
    assert host.calls("docker") == []


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_dry_run_build_builds_this_checkout(host: FakeHost, work: Path) -> None:
    """PRD 011 F2: "--dry-run --build --port 9000 prints + docker build -t mealie-manager:local
    <repo root> and a docker run with -p 9000:8000 ... mealie-manager:local"."""
    result = _deploy(host, work, "--dry-run", "--build", "--port", "9000")

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    assert f"+ docker build -t mealie-manager:local {ROOT}" in commands
    assert not any(line.startswith("+ docker pull") for line in commands)
    runs = [line for line in commands if line.startswith("+ docker run ")]
    assert len(runs) == 1
    assert " -p 9000:8000 " in runs[0]
    assert runs[0].endswith(" mealie-manager:local")
    assert list(work.iterdir()) == []


@pytest.mark.skip(reason="pending: F60 docker deploy script")
def test_f60_first_run_creates_a_private_env_file_and_starts_the_container(
    host: FakeHost, work: Path
) -> None:
    """PRD 011 F2: "the env file is created with mode 0600, a MEALIE_MANAGER_SECRET_KEY of 64
    characters, and the given TZ", and "the health check is skipped by a
    MM_DEPLOY_HEALTH_TIMEOUT=0 override"."""
    env_file = work / "mm.env"

    result = _deploy(host, work, "--env-file", str(env_file), "--tz", "Europe/London")

    assert result.returncode == 0, result.stderr
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    text = env_file.read_text(encoding="utf-8")
    assert re.search(r"^MEALIE_MANAGER_SECRET_KEY=\S{64}$", text, re.MULTILINE)
    assert re.search(r"^TZ=Europe/London$", text, re.MULTILINE)
    assert ["pull", IMAGE] in host.calls("docker")
    runs = [call for call in host.calls("docker") if call[:1] == ["run"]]
    assert runs == [
        _run_line("mealie-manager", "8000", "mealie-manager-data", env_file, IMAGE).split()[2:]
    ]
    assert re.search(r"Mealie Manager is running at http://\S+:8000", result.stdout)


@pytest.mark.skip(reason="pending: F60 docker deploy script")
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


@pytest.mark.skip(reason="pending: F60 docker deploy script")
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


@pytest.mark.skip(reason="pending: F60 docker deploy script")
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
