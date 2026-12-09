"""PRD 012 feature 2: deploy/release/version.py is the one place versions are worked out."""

import ast
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from tests.acceptance.release_helpers import VERSION_SCRIPT, Repo, run_version

MATCH = "v[0-9]*.[0-9]*.[0-9]*"


def _repo(tmp_path: Path) -> Repo:
    return Repo(tmp_path / "repo")


def _describe(repo: Repo) -> str:
    result = run_version(repo.path, "describe")
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def _next(repo: Repo, bump: str) -> str:
    result = run_version(repo.path, "next", "--bump", bump)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_on_a_release_tag_prints_that_version(tmp_path: Path) -> None:
    """PRD 012 F2: "If HEAD carries a release tag vX.Y.Z, it prints X.Y.Z"."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.2.0")

    assert _describe(repo) == "0.2.0"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_after_commits_prints_the_next_patch_dev_version(tmp_path: Path) -> None:
    """PRD 012 F2: "In a repo tagged v0.1.0 with 3 commits since, describe prints
    0.1.1.dev3+g<sha>"."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.1.0")
    for name in ("a", "b", "c"):
        sha = repo.commit(name)

    assert _describe(repo) == f"0.1.1.dev3+g{sha}"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_with_no_release_tag_prints_zero_with_the_sha(tmp_path: Path) -> None:
    """PRD 012 F2: "With no release tag at all, it prints 0.0.0+g<7-char sha>"."""
    repo = _repo(tmp_path)
    sha = repo.commit("first")

    assert _describe(repo) == f"0.0.0+g{sha}"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_ignores_tags_that_are_not_release_tags(tmp_path: Path) -> None:
    """PRD 012 F2: "Tags that aren't exactly v + three dot-separated numbers (for example v1.2,
    v1.2.3-rc1 or latest) are ignored"."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.4.0")
    sha = repo.commit("second")
    for name in ("v1.2", "v1.2.3-rc1", "latest"):
        repo.tag(name)

    assert _describe(repo) == f"0.4.1.dev1+g{sha}"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_uses_the_newest_tag_reachable_from_head(tmp_path: Path) -> None:
    """PRD 012 F2: "If the newest release tag reachable from HEAD is vX.Y.Z"; a tag on another
    branch does not count."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.1.0")
    repo.git("switch", "-q", "-c", "other")
    repo.commit("elsewhere")
    repo.tag("v0.9.0")
    repo.git("switch", "-q", "main")
    sha = repo.commit("on main")

    assert _describe(repo) == f"0.1.1.dev1+g{sha}"


@pytest.mark.skip(reason="pending: F64 version helper")
@pytest.mark.parametrize(
    ("bump", "expected"), [("patch", "0.3.5"), ("minor", "0.4.0"), ("major", "1.0.0")]
)
def test_f64_next_bumps_the_highest_release_tag(tmp_path: Path, bump: str, expected: str) -> None:
    """PRD 012 F2: "From 0.3.4: patch -> 0.3.5, minor -> 0.4.0, major -> 1.0.0"."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.3.4")
    repo.commit("second")

    assert _next(repo, bump) == expected


@pytest.mark.skip(reason="pending: F64 version helper")
@pytest.mark.parametrize("bump", ["patch", "minor", "major"])
def test_f64_next_with_no_release_tag_is_0_1_0(tmp_path: Path, bump: str) -> None:
    """PRD 012 F2: "With no release tag, it prints 0.1.0 whatever the bump"."""
    repo = _repo(tmp_path)
    repo.commit("first")

    assert _next(repo, bump) == "0.1.0"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_next_sorts_by_version_not_by_date(tmp_path: Path) -> None:
    """PRD 012 F2: "next with tags v0.9.0 and v0.10.0 gives 0.11.0 for minor"; the older-dated
    tag holds the higher version here."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.10.0")
    repo.commit("second")
    repo.tag("v0.9.0")
    repo.commit("third")

    assert _next(repo, "minor") == "0.11.0"
    assert _next(repo, "patch") == "0.10.1"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_next_ignores_tags_that_are_not_release_tags(tmp_path: Path) -> None:
    """PRD 012 F2: v1.2, v1.2.3-rc1 and latest are ignored by next as well."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.3.4")
    repo.commit("second")
    for name in ("v1.2", "v1.2.3-rc1", "latest", "v9.9.9-beta"):
        repo.tag(name)

    assert _next(repo, "patch") == "0.3.5"


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_next_refuses_a_commit_that_is_already_released(tmp_path: Path) -> None:
    """PRD 012 F2: "If HEAD already carries a release tag, it exits 1 with HEAD is already
    released as vX.Y.Z. on stderr"."""
    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.3.4")

    result = run_version(repo.path, "next", "--bump", "minor")

    assert result.returncode == 1
    assert result.stderr.strip() == "HEAD is already released as v0.3.4."
    assert result.stdout == ""


@pytest.mark.skip(reason="pending: F64 version helper")
@pytest.mark.parametrize(
    "args",
    [
        ("next", "--bump", "huge"),
        ("next",),
        ("frobnicate",),
        (),
    ],
)
def test_f64_bad_command_or_bump_exits_2_with_usage(tmp_path: Path, args: tuple[str, ...]) -> None:
    """PRD 012 F2: "A bad --bump or command exits 2 with usage on stderr"."""
    repo = _repo(tmp_path)
    repo.commit("first")

    result = run_version(repo.path, *args)

    assert result.returncode == 2
    assert "usage" in result.stderr.lower()
    assert result.stdout == ""


@pytest.mark.skip(reason="pending: F64 version helper")
@pytest.mark.parametrize("args", [("describe",), ("next", "--bump", "minor")])
def test_f64_outside_a_git_repository_exits_1(tmp_path: Path, args: tuple[str, ...]) -> None:
    """PRD 012 F2: "Outside a git repo, it exits 1 with Not a git repository."."""
    folder = tmp_path / "plain"
    folder.mkdir()

    result = run_version(folder, *args, ceiling=tmp_path)

    assert result.returncode == 1
    assert result.stderr.strip() == "Not a git repository."


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_helper_imports_only_the_standard_library() -> None:
    """PRD 012 F2: "A standard-library Python script (no third-party imports, Python 3.11+)"."""
    tree = ast.parse(VERSION_SCRIPT.read_text(encoding="utf-8"))
    modules = {
        alias.name.split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
    } | {
        (node.module or "").split(".")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.level == 0
    }

    assert modules
    assert modules <= set(sys.stdlib_module_names)


@pytest.mark.skip(reason="pending: F64 version helper")
def test_f64_describe_matches_hatch_vcs_for_the_same_commit(tmp_path: Path) -> None:
    """PRD 012 F2: "uv run --locked python -c with hatch-vcs in that same repo gives the same
    describe string". Skipped, with the reason, when hatch-vcs cannot be fetched offline."""
    uv = shutil.which("uv")
    if uv is None:
        pytest.skip("uv is not on PATH")
    probe = subprocess.run(  # noqa: S603  # the project's toolchain
        [uv, "run", "--no-project", "--with", "hatch-vcs", "python", "-c", "import setuptools_scm"],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    if probe.returncode != 0:
        pytest.skip(f"hatch-vcs cannot be built offline: {probe.stderr.strip()[-200:]}")

    repo = _repo(tmp_path)
    repo.commit("first")
    repo.tag("v0.1.0")
    for name in ("a", "b", "c"):
        repo.commit(name)
    code = (
        "from setuptools_scm import get_version;"
        "print(get_version(root='.', fallback_version='0.0.0',"
        " git_describe_command=['git','describe','--dirty','--tags','--long',"
        f"'--match','{MATCH}']))"
    )
    built = subprocess.run(  # noqa: S603  # the project's toolchain
        [uv, "run", "--no-project", "--with", "hatch-vcs", "python", "-c", code],
        cwd=repo.path,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )

    assert built.returncode == 0, built.stderr
    assert built.stdout.strip() == _describe(repo)
