"""The version helper's failure paths and tag choice (T074, ADR-027)."""

from pathlib import Path

import pytest

from tests.acceptance.release_helpers import GIT, Repo, run_version


def fake_git(folder: Path, body: str) -> str:
    """A ``git`` shell script in ``folder`` running ``body`` first; returns the PATH to use."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "git"
    script.write_text(f'#!/bin/sh\n{body}\nexec "{GIT}" "$@"\n', encoding="utf-8")
    script.chmod(0o755)
    return f"{folder}:/usr/bin:/bin"


def test_describe_failure_other_than_no_tag_exits_with_git_message(tmp_path: Path) -> None:
    repo = Repo(tmp_path / "repo")
    repo.commit()
    repo.tag("v1.0.0")
    path = fake_git(
        tmp_path / "fake", 'if [ "$1" = describe ]; then echo "fatal: boom" >&2; exit 128; fi'
    )
    # A tag on a commit before HEAD, so describe has to run.
    repo.commit("later")
    result = run_version(repo.path, "describe", path=path)
    assert result.returncode == 1
    assert "fatal: boom" in result.stderr
    assert result.stdout == ""


@pytest.mark.parametrize("order", [("v0.9.0", "v0.10.0"), ("v0.10.0", "v0.9.0")])
def test_describe_picks_the_highest_release_tag_on_head(
    tmp_path: Path, order: tuple[str, str]
) -> None:
    repo = Repo(tmp_path / "repo")
    repo.commit()
    for name in order:
        repo.tag(name)
    repo.tag("v9.9.9-rc1")
    result = run_version(repo.path, "describe")
    assert result.returncode == 0
    assert result.stdout.strip() == "0.10.0"


@pytest.mark.parametrize("command", [["describe"], ["next", "--bump", "patch"]])
def test_dubious_ownership_shows_git_message(tmp_path: Path, command: list[str]) -> None:
    repo = Repo(tmp_path / "repo")
    repo.commit()
    path = fake_git(
        tmp_path / "fake",
        'if [ "$1" = rev-parse ] && [ "$2" = --git-dir ]; then\n'
        "  echo \"fatal: detected dubious ownership in repository at '/x'\" >&2\n"
        "  exit 128\n"
        "fi",
    )
    result = run_version(repo.path, *command, path=path)
    assert result.returncode == 1
    assert "dubious ownership" in result.stderr
    assert result.stderr.strip() != "Not a git repository."
    assert result.stdout == ""


def test_git_not_installed(tmp_path: Path) -> None:
    repo = Repo(tmp_path / "repo")
    repo.commit()
    empty = tmp_path / "empty"
    empty.mkdir()
    result = run_version(repo.path, "describe", path=str(empty))
    assert result.returncode == 1
    assert result.stderr.strip() == "git is not installed."
    assert result.stdout == ""


def test_describe_with_no_commits(tmp_path: Path) -> None:
    repo = Repo(tmp_path / "repo")
    result = run_version(repo.path, "describe")
    assert result.returncode == 1
    assert result.stderr.strip() == "No commits yet."
    assert result.stdout == ""
