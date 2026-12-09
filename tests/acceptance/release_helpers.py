"""Throwaway git repositories for the version helper and the scripts that call it (ADR-027)."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from tests.acceptance.deploy_helpers import ROOT

VERSION_SCRIPT = ROOT / "deploy" / "release" / "version.py"
GIT = shutil.which("git") or "git"


class Repo:
    """A git repository in a temp folder, with a fixed author and fixed, rising dates."""

    def __init__(self, path: Path) -> None:
        self.path = path
        path.mkdir(parents=True, exist_ok=True)
        self._tick = 0
        self.git("init", "-q", "-b", "main")

    def env(self) -> dict[str, str]:
        self._tick += 1
        stamp = f"2026-01-01T12:{self._tick // 60:02d}:{self._tick % 60:02d} +0000"
        return {
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
            "GIT_AUTHOR_DATE": stamp,
            "GIT_COMMITTER_DATE": stamp,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_SYSTEM": os.devnull,
        }

    def git(self, *args: str) -> str:
        result = subprocess.run(  # noqa: S603  # throwaway repo under tmp_path
            [GIT, *args],
            cwd=self.path,
            env=self.env(),
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"git {args}: {result.stderr}"
        return result.stdout.strip()

    def commit(self, name: str = "change") -> str:
        """A new commit that changes one file; returns its 7-character sha."""
        target = self.path / "history.txt"
        with target.open("a", encoding="utf-8") as handle:
            handle.write(f"{name}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", name)
        return self.sha()

    def tag(self, name: str) -> None:
        self.git("tag", "-a", name, "-m", name)

    def sha(self) -> str:
        return self.git("rev-parse", "--short=7", "HEAD")


def run_version(
    repo_path: Path, *args: str, ceiling: Path | None = None, path: str | None = None
) -> subprocess.CompletedProcess[str]:
    """Run ``deploy/release/version.py`` with the current folder set to ``repo_path``.

    ``path``, when given, replaces ``PATH`` in the child's environment.
    """
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    if path is not None:
        env["PATH"] = path
    if ceiling is not None:
        env["GIT_CEILING_DIRECTORIES"] = str(ceiling)
    return subprocess.run(  # noqa: S603  # the project's own script
        [sys.executable, str(VERSION_SCRIPT), *args],
        cwd=repo_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def copy_scripts(folder: Path) -> None:
    """Copy the deploy scripts, the version helper and the Dockerfile into ``folder``."""
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copytree(
        ROOT / "deploy",
        folder / "deploy",
        ignore=shutil.ignore_patterns("__pycache__"),
        dirs_exist_ok=True,
    )
    shutil.copy2(ROOT / "Dockerfile", folder / "Dockerfile")


def checkout_with_scripts(repo: Repo) -> None:
    """Copy the scripts into ``repo`` and commit them."""
    copy_scripts(repo.path)
    repo.commit("add the scripts")
