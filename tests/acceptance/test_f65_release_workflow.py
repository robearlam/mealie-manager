"""PRD 012 feature 3: a manual Release workflow publishes a version (ADR-027).

Replaces AT-060 (the image workflow). The workflow is only parsed here; nothing runs it.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]  # no stubs; ADR-026 adds no types-PyYAML

WORKFLOWS = Path(__file__).parents[2] / ".github" / "workflows"
RELEASE = WORKFLOWS / "release.yml"
IMAGE = "ghcr.io/robearlam/mealie-manager"


def _workflow(path: Path = RELEASE) -> dict[Any, Any]:
    loaded: dict[Any, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return loaded


def _job() -> dict[str, Any]:
    jobs = _workflow()["jobs"]
    assert len(jobs) == 1, "release.yml has one job"
    job: dict[str, Any] = next(iter(jobs.values()))
    return job


def _steps() -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = _job()["steps"]
    return steps


def _text(step: dict[str, Any]) -> str:
    return str(step.get("run", "")) + "\n" + str(step.get("with", ""))


def _first(*needles: str) -> int:
    """The index of the first step whose run or with text holds every one of ``needles``."""
    for number, step in enumerate(_steps()):
        text = _text(step)
        if all(needle in text for needle in needles):
            return number
    raise AssertionError(f"no step holds {needles}")


def _action(name: str) -> dict[str, Any]:
    matches = [s for s in _steps() if str(s.get("uses", "")).startswith(f"{name}@")]
    assert len(matches) == 1, f"release.yml must use {name} exactly once"
    return matches[0]


def _lines(value: str) -> list[str]:
    return [line.strip() for line in value.splitlines() if line.strip()]


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_runs_only_by_hand_with_bump_and_dry_run_inputs() -> None:
    """PRD 012 F3: "runs only on workflow_dispatch, with inputs: bump: a choice of minor, patch,
    major, default minor; dry_run: a boolean, default false"."""
    # PyYAML reads the `on` key as the boolean True.
    triggers = _workflow()[True]

    assert set(triggers) == {"workflow_dispatch"}
    inputs = triggers["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"bump", "dry_run"}
    assert inputs["bump"]["type"] == "choice"
    assert inputs["bump"]["options"] == ["minor", "patch", "major"]
    assert inputs["bump"]["default"] == "minor"
    assert inputs["dry_run"]["type"] == "boolean"
    assert inputs["dry_run"]["default"] is False


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_permissions_and_concurrency() -> None:
    """PRD 012 F3: "permissions: contents: write, packages: write, checks: read and
    concurrency: release (it never cancels a run in progress)"."""
    workflow = _workflow()
    declared = [workflow.get("permissions"), _job().get("permissions")]
    permissions = [item for item in declared if item is not None]
    concurrency = workflow.get("concurrency") or _job().get("concurrency")

    assert permissions
    assert all(
        item == {"contents": "write", "packages": "write", "checks": "read"} for item in permissions
    )
    assert concurrency == {"group": "release", "cancel-in-progress": False}


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_refuses_off_main_then_checks_out_the_full_history() -> None:
    """PRD 012 F3: steps 1 and 2: "Refuses unless it's run on main: Releases are made from main
    only."; "Checks out with full history (fetch-depth: 0)"."""
    refuse = _first("Releases are made from main only.")
    checkout = next(
        number
        for number, step in enumerate(_steps())
        if str(step.get("uses", "")).startswith("actions/checkout@")
    )

    assert refuse < checkout
    assert "refs/heads/main" in str(_steps()[refuse]) or "main" in _text(_steps()[refuse])
    assert _steps()[checkout]["with"]["fetch-depth"] == 0


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_requires_green_validate_and_docker_check_runs() -> None:
    """PRD 012 F3 step 3: "Through gh api, it reads the check runs for the commit and requires
    validate and docker to have concluded success. Otherwise it fails with CI has not passed on
    <sha>; release refused."."""
    number = _first("gh api", "check-runs")
    step = _steps()[number]
    text = _text(step)

    assert "validate" in text
    assert "docker" in text
    assert "success" in text
    assert "CI has not passed on" in text
    assert "release refused." in text
    assert number > _first("Releases are made from main only.")
    assert number < _first("version.py")


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_works_out_the_version_with_the_helper_and_the_bump_input() -> None:
    """PRD 012 F3 step 4: "python3 deploy/release/version.py next --bump <bump> gives X.Y.Z",
    written to the job summary with the list of PRs since the previous tag. Inputs reach the
    shell through env, not by interpolation (ADR-027)."""
    step = _steps()[_first("deploy/release/version.py next --bump")]

    assert "python3 deploy/release/version.py next --bump" in step["run"]
    assert "inputs.bump" in str(step.get("env", {}))
    assert "inputs." not in step["run"]
    assert "GITHUB_STEP_SUMMARY" in step["run"]
    for other in _steps():
        assert "${{ inputs." not in str(other.get("run", "")), "inputs go through env:"


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_builds_both_platforms_with_the_version_and_pushes_unless_dry_run() -> None:
    """PRD 012 F3 step 5: "Builds the image for linux/amd64,linux/arm64 (Buildx and QEMU) with
    --build-arg APP_VERSION=X.Y.Z"; "it pushes unless dry_run. It logs in with GITHUB_TOKEN"."""
    build = _action("docker/build-push-action")["with"]
    login = _action("docker/login-action")

    assert build["platforms"] == "linux/amd64,linux/arm64"
    assert "APP_VERSION=" in build["build-args"]
    assert "inputs.dry_run" in str(build["push"])
    assert str(build["push"]).replace(" ", "").startswith("${{!")
    assert login["with"]["registry"] == "ghcr.io"
    assert re.search(r"secrets\.GITHUB_TOKEN|github\.token", str(login["with"]["password"]))
    assert "inputs.dry_run" in str(login.get("if", ""))
    _action("docker/setup-qemu-action")
    _action("docker/setup-buildx-action")
    secrets = set(re.findall(r"secrets\.(\w+)", RELEASE.read_text(encoding="utf-8")))
    assert secrets <= {"GITHUB_TOKEN"}


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_tags_are_x_y_z_x_y_and_latest_with_the_version_label() -> None:
    """PRD 012 F3 step 5: "Tags: ghcr.io/robearlam/mealie-manager:X.Y.Z, :X.Y and :latest,
    through docker/metadata-action with explicit type=raw tags"; labels source, revision and
    version = X.Y.Z."""
    metadata = _action("docker/metadata-action")["with"]
    rules = _lines(metadata["tags"])

    assert _lines(metadata["images"]) == [IMAGE]
    assert len(rules) == 3
    assert all(rule.startswith("type=raw,") for rule in rules)
    values = [rule.split("value=", 1)[1] for rule in rules]
    assert "latest" in values
    assert sum("latest" not in value and ".." not in value for value in values) == 2
    assert "latest=false" in _lines(metadata["flavor"])
    assert "org.opencontainers.image.version=" in metadata["labels"]
    build = _action("docker/build-push-action")["with"]
    assert re.search(r"steps\.\w+\.outputs\.tags", build["tags"])
    assert re.search(r"steps\.\w+\.outputs\.labels", build["labels"])


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_pushes_the_image_before_the_tag_and_the_release() -> None:
    """PRD 012 F3 step 6: "creates the annotated tag vX.Y.Z on the commit and pushes it, then
    runs gh release create vX.Y.Z --verify-tag --generate-notes --title "vX.Y.Z"". "The image is
    pushed before the tag"."""
    steps = _steps()
    image = next(
        n for n, s in enumerate(steps) if str(s.get("uses", "")).startswith("docker/build-push")
    )
    tag = _first("git tag -a")
    push = _first("git push origin")
    release = _first("gh release create")

    assert "--verify-tag" in steps[release]["run"]
    assert "--generate-notes" in steps[release]["run"]
    assert "--title" in steps[release]["run"]
    assert image < tag <= push < release
    for number in {tag, push, release}:
        assert "inputs.dry_run" in str(steps[number].get("if", ""))


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_a_dry_run_says_what_it_would_release() -> None:
    """PRD 012 F3: "A dry run does steps 1 to 5 without pushing anything, and ends with Dry run:
    would release vX.Y.Z. in the summary"."""
    step = _steps()[_first("Dry run: would release v")]

    assert "inputs.dry_run" in str(step.get("if", ""))
    assert "GITHUB_STEP_SUMMARY" in step["run"]
    assert _steps()[-1] is step or "inputs.dry_run" in str(_steps()[-1].get("if", ""))


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_every_action_is_pinned_to_a_major_version() -> None:
    """PRD 012 F3: "Every third-party action is pinned to a major version, like ci.yml"."""
    used = [str(step["uses"]) for step in _steps() if "uses" in step]

    assert used
    assert all(re.fullmatch(r"[\w.-]+/[\w./-]+@v\d+", item) for item in used), used


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_the_image_workflow_is_gone() -> None:
    """PRD 012 Change 2: "image.yml is deleted, and the new Release workflow is the only thing
    that publishes images"."""
    assert not (WORKFLOWS / "image.yml").exists()
    publishers = [
        path.name
        for path in sorted(WORKFLOWS.glob("*.y*ml"))
        if "docker/build-push-action" in path.read_text(encoding="utf-8")
        and "push: true" in path.read_text(encoding="utf-8")
    ]
    assert publishers == []


@pytest.mark.skip(reason="pending: F65 release workflow")
def test_f65_no_workflow_triggers_on_a_pushed_tag() -> None:
    """PRD 012 F3: "nothing in the repo triggers on push with tags any more"."""
    paths = sorted([*WORKFLOWS.glob("*.yml"), *WORKFLOWS.glob("*.yaml")])

    assert RELEASE in paths
    for path in paths:
        triggers = _workflow(path)[True]
        if isinstance(triggers, dict):
            push = triggers.get("push") or {}
            assert "tags" not in push, path.name
            assert "tags-ignore" not in push, path.name
