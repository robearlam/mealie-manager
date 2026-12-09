"""PRD 012 change 4: create-lxc.sh installs with the version and says which it deploys (ADR-027).

Adds to AT-062. The script runs against a stand-in host from a throwaway repository, so the
version is known; only ``--dry-run`` is used.
"""

import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import run_script
from tests.acceptance.release_helpers import Repo, checkout_with_scripts, copy_scripts
from tests.fakes.fake_host import FakeHost


def _checkout(tmp_path: Path) -> Repo:
    repo = Repo(tmp_path / "checkout")
    checkout_with_scripts(repo)
    repo.tag("v0.2.0")
    return repo


def _dry_run(tmp_path: Path, root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    host = FakeHost(tmp_path / "host", real_git=True)
    work = tmp_path / "work"
    work.mkdir()
    script = root / "deploy" / "proxmox" / "create-lxc.sh"
    result = run_script(script, "--dry-run", *args, env=host.env(), cwd=work)
    assert result.returncode == 0, result.stderr
    for command in ("pct", "pveam", "pvesh"):
        assert host.calls(command) == []
    return result


def _sync_lines(result: subprocess.CompletedProcess[str]) -> list[str]:
    return [
        line
        for line in result.stdout.splitlines()
        if line.startswith("+ ") and "uv sync --locked --no-dev" in line
    ]


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_update_says_the_version_before_it_pushes_anything(tmp_path: Path) -> None:
    """PRD 012 C4: "--dry-run --update 123 on a checkout at the v0.2.0 tag prints Deploying
    Mealie Manager 0.2.0 (commit 1a2b3c4)." and "Before pushing, the script always prints"
    it."""
    repo = _checkout(tmp_path)

    result = _dry_run(tmp_path, repo.path, "--update", "123")

    lines = result.stdout.splitlines()
    notice = f"Deploying Mealie Manager 0.2.0 (commit {repo.sha()})."
    assert notice in lines
    first_command = next(n for n, line in enumerate(lines) if line.startswith("+ "))
    assert lines.index(notice) < first_command


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_update_installs_with_the_version(tmp_path: Path) -> None:
    """PRD 012 C4: "its uv sync line includes SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0"; ADR-027
    keeps UV_PYTHON_INSTALL_DIR and uv sync on the same line."""
    repo = _checkout(tmp_path)

    result = _dry_run(tmp_path, repo.path, "--update", "123")

    syncs = _sync_lines(result)
    assert len(syncs) == 1
    assert "SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0" in syncs[0]
    assert "UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python" in syncs[0]


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_create_says_the_version_and_installs_with_it(tmp_path: Path) -> None:
    """PRD 012 C4: "create and --update" both install with the version."""
    repo = _checkout(tmp_path)

    result = _dry_run(tmp_path, repo.path)

    assert f"Deploying Mealie Manager 0.2.0 (commit {repo.sha()})." in result.stdout.splitlines()
    syncs = _sync_lines(result)
    assert len(syncs) == 1
    assert "SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0" in syncs[0]


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_a_commit_after_the_tag_deploys_its_dev_version(tmp_path: Path) -> None:
    """PRD 012 F2: the archive has no .git, so the version is worked out from the checkout:
    one commit after v0.2.0 is 0.2.1.dev1+g<sha>."""
    repo = _checkout(tmp_path)
    sha = repo.commit("after the tag")
    version = f"0.2.1.dev1+g{sha}"

    result = _dry_run(tmp_path, repo.path, "--update", "123")

    assert f"Deploying Mealie Manager {version} (commit {sha})." in result.stdout.splitlines()
    assert f"SETUPTOOLS_SCM_PRETEND_VERSION={version}" in _sync_lines(result)[0]


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_dirty_tree_notice_stays_after_the_version_line(tmp_path: Path) -> None:
    """PRD 012 C4: "The dirty-tree warning stays, after that line." Its wording is AT-062's."""
    repo = _checkout(tmp_path)
    (repo.path / "history.txt").write_text("uncommitted\n", encoding="utf-8")

    result = _dry_run(tmp_path, repo.path, "--update", "123")

    lines = result.stdout.splitlines()
    sha = repo.sha()
    version_line = lines.index(f"Deploying Mealie Manager 0.2.0 (commit {sha}).")
    notice = lines.index(f"Deploying commit {sha}; uncommitted changes are not included.")
    assert version_line < notice


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_clean_tree_prints_the_version_line_and_no_dirty_notice(tmp_path: Path) -> None:
    """PRD 012 C4: the version line is always printed; the notice only for a dirty tree."""
    repo = _checkout(tmp_path)

    result = _dry_run(tmp_path, repo.path, "--update", "123")

    assert "Deploying Mealie Manager 0.2.0" in result.stdout
    assert "uncommitted changes" not in result.stdout + result.stderr


@pytest.mark.skip(reason="pending: F67 proxmox version")
def test_f67_a_copy_with_no_git_history_deploys_version_zero(tmp_path: Path) -> None:
    """ADR-027: the version lookup never fails the script; with no history it is 0.0.0."""
    folder = tmp_path / "archive"
    copy_scripts(folder)

    result = _dry_run(tmp_path, folder, "--update", "123")

    assert "Deploying Mealie Manager 0.0.0 (commit " in result.stdout
    syncs = _sync_lines(result)
    assert syncs
    assert "SETUPTOOLS_SCM_PRETEND_VERSION=0.0.0" in syncs[0]
