#!/usr/bin/env python3
"""Work out versions from git tags: the one place this is done (ADR-027).

    version.py describe            print the version of HEAD
    version.py next --bump KIND    print the version the next release gets

Only tags that are exactly ``v`` plus three dot-separated numbers count. Standard library only.
"""

import argparse
import os
import re
import subprocess
import sys

RELEASE_TAG = re.compile(r"v(\d+)\.(\d+)\.(\d+)", re.ASCII)
MATCH_GLOB = "v[0-9]*.[0-9]*.[0-9]*"
DESCRIBED = re.compile(r"v(\d+)\.(\d+)\.(\d+)-(\d+)-g([0-9a-f]+)", re.ASCII)

NO_TAG = ("no names found", "no tags can describe")
NOT_A_REPOSITORY = "not a git repository"

Version = tuple[int, int, int]


def _fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603  # fixed git command, no shell
        ["git", *args],  # noqa: S607  # git is looked up on PATH on purpose
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "LC_ALL": "C"},
    )


def _git_failure(result: subprocess.CompletedProcess[str]) -> str:
    return result.stderr.strip() or "git failed."


def _release_version(tag: str) -> Version | None:
    found = RELEASE_TAG.fullmatch(tag)
    if found is None:
        return None
    return int(found.group(1)), int(found.group(2)), int(found.group(3))


def _tag_name(version: Version) -> str:
    return "v{}.{}.{}".format(*version)


def _release_versions(output: str) -> list[Version]:
    versions = (_release_version(line.strip()) for line in output.splitlines())
    return [v for v in versions if v is not None]


def _describe() -> int:
    short = _git("rev-parse", "--short=7", "HEAD")
    if short.returncode != 0:
        return _fail("No commits yet.")
    on_head = _git("tag", "--points-at", "HEAD")
    if on_head.returncode != 0:
        return _fail(_git_failure(on_head))
    released = _release_versions(on_head.stdout)
    if released:
        print("{}.{}.{}".format(*max(released)))
        return 0
    tags = _git("tag", "--list")
    if tags.returncode != 0:
        return _fail(_git_failure(tags))
    args = ["describe", "--tags", "--long", "--abbrev=7", "--match", MATCH_GLOB]
    for tag in tags.stdout.splitlines():
        tag = tag.strip()
        if tag and _release_version(tag) is None:
            args += ["--exclude", tag]
    described = _git(*args)
    if described.returncode != 0:
        if any(phrase in described.stderr.lower() for phrase in NO_TAG):
            print(f"0.0.0+g{short.stdout.strip()}")
            return 0
        return _fail(_git_failure(described))
    found = DESCRIBED.fullmatch(described.stdout.strip())
    if found is None:
        return _fail(_git_failure(described))
    major, minor, patch, count = (int(found.group(i)) for i in range(1, 5))
    if count == 0:
        print(f"{major}.{minor}.{patch}")
    else:
        print(f"{major}.{minor}.{patch + 1}.dev{count}+g{found.group(5)}")
    return 0


def _next(bump: str) -> int:
    tags = _git("tag", "--list")
    if tags.returncode != 0:
        return _fail(_git_failure(tags))
    versions = _release_versions(tags.stdout)
    if not versions:
        print("0.1.0")
        return 0
    on_head = _git("tag", "--points-at", "HEAD")
    if on_head.returncode != 0:
        return _fail(_git_failure(on_head))
    released = _release_versions(on_head.stdout)
    if released:
        return _fail(f"HEAD is already released as {_tag_name(max(released))}.")
    major, minor, patch = max(versions)
    if bump == "major":
        print(f"{major + 1}.0.0")
    elif bump == "minor":
        print(f"{major}.{minor + 1}.0")
    else:
        print(f"{major}.{minor}.{patch + 1}")
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="version.py", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("describe", help="print the version of HEAD")
    following = commands.add_parser("next", help="print the version the next release gets")
    following.add_argument("--bump", required=True, choices=["minor", "patch", "major"])
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        inside = _git("rev-parse", "--git-dir")
    except FileNotFoundError:
        return _fail("git is not installed.")
    if inside.returncode != 0:
        if NOT_A_REPOSITORY in inside.stderr.lower():
            return _fail("Not a git repository.")
        return _fail(_git_failure(inside))
    if args.command == "describe":
        return _describe()
    return _next(args.bump)


if __name__ == "__main__":
    raise SystemExit(main())
