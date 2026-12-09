"""PRD 012 change 3: deploy.sh --build labels its build with the version (ADR-027).

Replaces the build-line test of AT-061 (``test_f60_dry_run_build_builds_this_checkout``). The
script runs from a throwaway repository, so its version is known.
"""

import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import run_script
from tests.acceptance.release_helpers import Repo, checkout_with_scripts, copy_scripts
from tests.fakes.fake_host import FakeHost


def _tagged_checkout(tmp_path: Path, tag: str = "v0.2.0") -> Repo:
    repo = Repo(tmp_path / "checkout")
    checkout_with_scripts(repo)
    repo.tag(tag)
    return repo


def _deploy(
    tmp_path: Path, root: Path, *args: str, real_git: bool = True
) -> subprocess.CompletedProcess[str]:
    host = FakeHost(tmp_path / "host", real_git=real_git)
    work = tmp_path / "work"
    work.mkdir()
    env = host.env(MM_DEPLOY_HEALTH_TIMEOUT="0")
    result = run_script(root / "deploy" / "docker" / "deploy.sh", *args, env=env, cwd=work)
    assert list(work.iterdir()) == []
    return result


def _commands(result: subprocess.CompletedProcess[str]) -> list[str]:
    return [line for line in result.stdout.splitlines() if line.startswith("+ ")]


@pytest.mark.skip(reason="pending: F66 docker build version")
def test_f66_dry_run_build_passes_the_tagged_version(tmp_path: Path) -> None:
    """PRD 012 C3: "on a checkout of the commit tagged v0.2.0, --dry-run --build prints + docker
    build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local <repo root>"."""
    repo = _tagged_checkout(tmp_path)

    result = _deploy(tmp_path, repo.path, "--dry-run", "--build", "--port", "9000")

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    root = repo.path.resolve()
    assert (
        f"+ docker build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local {root}" in commands
    )
    assert not any(line.startswith("+ docker pull") for line in commands)
    runs = [line for line in commands if line.startswith("+ docker run ")]
    assert len(runs) == 1
    assert " -p 9000:8000 " in runs[0]
    assert runs[0].endswith(" mealie-manager:local")


@pytest.mark.skip(reason="pending: F66 docker build version")
def test_f66_a_commit_after_the_tag_builds_a_dev_version(tmp_path: Path) -> None:
    """PRD 012 F2 and C3: the version is what ``version.py describe`` prints, so one commit
    after v0.2.0 is 0.2.1.dev1+g<sha>."""
    repo = _tagged_checkout(tmp_path)
    sha = repo.commit("after the tag")

    result = _deploy(tmp_path, repo.path, "--dry-run", "--build")

    assert result.returncode == 0, result.stderr
    expected = f"+ docker build --build-arg APP_VERSION=0.2.1.dev1+g{sha} -t mealie-manager:local "
    assert any(line.startswith(expected) for line in _commands(result))


@pytest.mark.skip(reason="pending: F66 docker build version")
def test_f66_a_checkout_with_no_git_history_builds_version_zero(tmp_path: Path) -> None:
    """ADR-027: the version lookup never fails the script; with no history it is 0.0.0."""
    folder = tmp_path / "archive"
    copy_scripts(folder)

    result = _deploy(tmp_path, folder, "--dry-run", "--build")

    assert result.returncode == 0, result.stderr
    assert any(
        line.startswith("+ docker build --build-arg APP_VERSION=0.0.0 -t mealie-manager:local ")
        for line in _commands(result)
    )


@pytest.mark.skip(reason="pending: F66 docker build version")
def test_f66_without_build_nothing_changes(tmp_path: Path) -> None:
    """PRD 012 C3: "Without --build, nothing changes. The default image stays
    ghcr.io/robearlam/mealie-manager:latest"."""
    repo = _tagged_checkout(tmp_path)

    result = _deploy(tmp_path, repo.path, "--dry-run")

    assert result.returncode == 0, result.stderr
    commands = _commands(result)
    assert "+ docker pull ghcr.io/robearlam/mealie-manager:latest" in commands
    assert not any("docker build" in line or "APP_VERSION" in line for line in commands)
    assert "0.2.0" not in result.stdout
