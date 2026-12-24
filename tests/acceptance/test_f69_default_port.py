"""PRD 013 change 3: port 6325 replaces 8000 (ADR-028).

Replaces the port assertions of AT-061 (``test_f60_dry_run_prints_the_commands_and_creates_nothing``
and ``test_f60_first_run_creates_a_private_env_file_and_starts_the_container``) and of AT-067
(``test_f66_dry_run_build_passes_the_tagged_version``). Their other assertions are unchanged.
"""

import json
import re
import stat
import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import ROOT, run_script
from tests.acceptance.release_helpers import Repo, checkout_with_scripts
from tests.fakes.fake_host import FakeHost

SCRIPT = ROOT / "deploy" / "docker" / "deploy.sh"
IMAGE = "ghcr.io/robearlam/mealie-manager:latest"


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _deploy(
    tmp_path: Path, host: FakeHost, script: Path, *args: str
) -> subprocess.CompletedProcess[str]:
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    return run_script(script, *args, env=host.env(MM_DEPLOY_HEALTH_TIMEOUT="0"), cwd=work)


def _commands(result: subprocess.CompletedProcess[str]) -> list[str]:
    return [line for line in result.stdout.splitlines() if line.startswith("+ ")]


def _run_line(port: str, env_file: Path) -> str:
    return (
        f"+ docker run -d --name mealie-manager --restart unless-stopped -p {port}:6325 "
        f"-v mealie-manager-data:/data --env-file {env_file} {IMAGE}"
    )


@pytest.mark.skip(reason="pending: F69 default port 6325")
def test_f69_image_listens_on_6325() -> None:
    """PRD 013 C3: "Dockerfile: EXPOSE, the health check and the start command"; "The image's
    health check passes with the app listening on 6325 inside the container"."""
    dockerfile = _read("Dockerfile")

    assert re.search(r"^EXPOSE 6325$", dockerfile, re.MULTILINE)
    healthcheck = re.search(r"^HEALTHCHECK .*$", dockerfile, re.MULTILINE)
    assert healthcheck is not None
    assert "http://127.0.0.1:6325/healthz" in healthcheck.group(0)
    cmd = re.search(r"^CMD (\[.*\])$", dockerfile, re.MULTILINE)
    assert cmd is not None
    words = json.loads(cmd.group(1))
    assert words[words.index("--port") + 1] == "6325"


@pytest.mark.skip(reason="pending: F69 default port 6325")
def test_f69_compose_and_ci_use_6325() -> None:
    """PRD 013 C3: "docker-compose.yml: the mapping becomes 6325:6325"; ci.yml's "port mapping and
    health check URL in the docker job". Mealie stays at 9925."""
    compose = _read("docker-compose.yml")
    ci = _read(".github/workflows/ci.yml")

    assert "6325:6325" in compose
    assert "9925:9000" in compose
    assert "-p 6325:6325" in ci
    assert "http://localhost:6325/healthz" in ci
    assert "http://localhost:6325" in _read("README.md")


@pytest.mark.skip(reason="pending: F69 default port 6325")
def test_f69_no_use_of_port_8000_remains() -> None:
    """PRD 013 C3: "No use of port 8000 remains in the Dockerfile, docker-compose.yml, ci.yml,
    deploy/" (ct/ and install/ are checked with the installer)."""
    files = [ROOT / "Dockerfile", ROOT / "docker-compose.yml", ROOT / ".github/workflows/ci.yml"]
    files += sorted((ROOT / "deploy" / "docker").rglob("*.sh"))

    offenders = [str(path) for path in files if "8000" in path.read_text(encoding="utf-8")]

    assert offenders == []


@pytest.mark.skip(reason="pending: F69 default port 6325")
@pytest.mark.parametrize(("args", "port"), [((), "6325"), (("--port", "9000"), "9000")])
def test_f69_dry_run_publishes_to_6325(tmp_path: Path, args: tuple[str, ...], port: str) -> None:
    """PRD 013 C3: "--dry-run → the docker run line contains -p 6325:6325"; with "--port 9000" it
    "contains -p 9000:6325"."""
    host = FakeHost(tmp_path / "host")
    env_file = tmp_path / "x.env"

    result = _deploy(tmp_path, host, SCRIPT, "--dry-run", "--env-file", str(env_file), *args)

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    pull = commands.index(f"+ docker pull {IMAGE}")
    stop = commands.index("+ docker stop mealie-manager")
    run = commands.index(_run_line(port, env_file))
    assert pull < stop < run
    assert any(line.startswith("+ docker rm ") for line in commands[stop:run])
    assert not env_file.exists()
    assert host.calls("docker") == []


@pytest.mark.skip(reason="pending: F69 default port 6325")
def test_f69_first_run_starts_the_container_and_prints_the_url_on_6325(tmp_path: Path) -> None:
    """PRD 013 C3 (AT-061): "the expected docker run lines and the printed URL"; the env file is
    still created with mode 0600, a 64-character key and the given TZ."""
    host = FakeHost(tmp_path / "host")
    env_file = tmp_path / "mm.env"

    result = _deploy(tmp_path, host, SCRIPT, "--env-file", str(env_file), "--tz", "Europe/London")

    assert result.returncode == 0, result.stderr
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    text = env_file.read_text(encoding="utf-8")
    assert re.search(r"^MEALIE_MANAGER_SECRET_KEY=\S{64}$", text, re.MULTILINE)
    assert re.search(r"^TZ=Europe/London$", text, re.MULTILINE)
    assert ["pull", IMAGE] in host.calls("docker")
    runs = [call for call in host.calls("docker") if call[:1] == ["run"]]
    assert runs == [_run_line("6325", env_file).split()[2:]]
    assert re.search(r"Mealie Manager is running at http://\S+:6325", result.stdout)


@pytest.mark.skip(reason="pending: F69 default port 6325")
def test_f69_build_from_a_tagged_checkout_publishes_to_6325(tmp_path: Path) -> None:
    """PRD 013 C3 (AT-067): "-p 9000:8000 becomes -p 9000:6325"; the build still passes the
    tagged version."""
    repo = Repo(tmp_path / "checkout")
    checkout_with_scripts(repo)
    repo.tag("v0.2.0")
    host = FakeHost(tmp_path / "host", real_git=True)
    script = repo.path / "deploy" / "docker" / "deploy.sh"

    result = _deploy(tmp_path, host, script, "--dry-run", "--build", "--port", "9000")

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    root = repo.path.resolve()
    assert (
        f"+ docker build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local {root}" in commands
    )
    assert not any(line.startswith("+ docker pull") for line in commands)
    runs = [line for line in commands if line.startswith("+ docker run ")]
    assert len(runs) == 1
    assert " -p 9000:6325 " in runs[0]
    assert runs[0].endswith(" mealie-manager:local")
