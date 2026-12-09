"""PRD 011 feature 1: CI publishes the image to GHCR (ADR-026)."""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]  # no stubs; ADR-026 adds no types-PyYAML

WORKFLOW = Path(__file__).parents[2] / ".github" / "workflows" / "image.yml"
IMAGE = "ghcr.io/robearlam/mealie-manager"


def _workflow() -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    return loaded


def _steps() -> list[dict[str, Any]]:
    return [step for job in _workflow()["jobs"].values() for step in job["steps"]]


def _step(action: str) -> dict[str, Any]:
    matches = [step for step in _steps() if step.get("uses", "").startswith(f"{action}@")]
    assert len(matches) == 1, f"image.yml must use {action} exactly once"
    return matches[0]


def _lines(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]


@pytest.mark.skip(reason="pending: F59 image workflow")
def test_f59_runs_on_pushes_to_main_and_version_tags_only() -> None:
    """PRD 011 F1: "its triggers are push to main and tags matching v*, with no
    pull_request"."""
    # PyYAML reads the `on` key as the boolean True.
    triggers = _workflow()[True]

    assert set(triggers) == {"push"}
    assert triggers["push"] == {"branches": ["main"], "tags": ["v*"]}


@pytest.mark.skip(reason="pending: F59 image workflow")
def test_f59_may_write_packages_and_logs_in_with_the_built_in_token() -> None:
    """PRD 011 F1: "packages: write is set"; "it logs in with the built-in GITHUB_TOKEN ...
    No other secret is needed"."""
    workflow = _workflow()
    declared = [workflow.get("permissions")]
    declared += [job.get("permissions") for job in workflow["jobs"].values()]
    permissions = [item for item in declared if item is not None]

    assert permissions
    assert all(item == {"contents": "read", "packages": "write"} for item in permissions)
    login = _step("docker/login-action")["with"]
    assert login["registry"] == "ghcr.io"
    assert re.fullmatch(r"\$\{\{\s*secrets\.GITHUB_TOKEN\s*\}\}", login["password"])
    secrets = set(re.findall(r"secrets\.(\w+)", WORKFLOW.read_text(encoding="utf-8")))
    assert secrets == {"GITHUB_TOKEN"}


@pytest.mark.skip(reason="pending: F59 image workflow")
def test_f59_builds_and_pushes_the_named_image_for_both_platforms() -> None:
    """PRD 011 F1: "the image name is ghcr.io/robearlam/mealie-manager"; "the platforms are
    exactly linux/amd64,linux/arm64"; the OCI labels come from docker/metadata-action."""
    metadata = _step("docker/metadata-action")
    build = _step("docker/build-push-action")["with"]
    outputs = rf"\$\{{\{{\s*steps\.{metadata['id']}\.outputs\.%s\s*\}}\}}"

    assert _lines(metadata["with"]["images"]) == [IMAGE]
    assert build["platforms"] == "linux/amd64,linux/arm64"
    assert build["push"] is True
    assert re.fullmatch(outputs % "tags", build["tags"].strip())
    assert re.fullmatch(outputs % "labels", build["labels"].strip())
    assert build.get("file", "Dockerfile").removeprefix("./") == "Dockerfile"


@pytest.mark.skip(reason="pending: F59 image workflow")
def test_f59_tags_latest_on_main_short_sha_and_semver_on_tags() -> None:
    """PRD 011 F1: "the tag rules give latest only on the default branch, sha- short tags, and
    semver {{version}} and {{major}}.{{minor}} on tags"; "A tag doesn't move latest"."""
    metadata = _step("docker/metadata-action")["with"]
    rules = {frozenset(line.split(",")) for line in _lines(metadata["tags"])}

    assert rules == {
        frozenset({"type=raw", "value=latest", "enable={{is_default_branch}}"}),
        frozenset({"type=sha", "prefix=sha-", "format=short"}),
        frozenset({"type=semver", "pattern={{version}}"}),
        frozenset({"type=semver", "pattern={{major}}.{{minor}}"}),
    }
    assert "latest=false" in _lines(metadata["flavor"])


@pytest.mark.skip(reason="pending: F59 image workflow")
def test_f59_pins_every_action_to_its_major_version() -> None:
    """PRD 011 F1: "Every third-party action is pinned to a major version"; Stack Changes names
    the five Docker actions."""
    used = sorted(step["uses"] for step in _steps() if "uses" in step)

    assert used == [
        "actions/checkout@v4",
        "docker/build-push-action@v6",
        "docker/login-action@v3",
        "docker/metadata-action@v5",
        "docker/setup-buildx-action@v3",
        "docker/setup-qemu-action@v3",
    ]
