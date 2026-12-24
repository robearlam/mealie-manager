"""PRD 013 testing: CI runs the install steps in a Debian 13 container with systemd (ADR-028)."""

import re

import pytest

from tests.acceptance.deploy_helpers import ROOT, assert_bash_syntax

SCRIPT = ROOT / "tests" / "ci" / "proxmox-install.sh"
SHIM = ROOT / "tests" / "ci" / "fake-release.func"


def _jobs() -> dict[str, str]:
    """Each job of ci.yml with its text."""
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    parts = re.split(r"^  ([\w-]+):\n", ci.split("\njobs:\n", 1)[1], flags=re.MULTILINE)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


@pytest.mark.skip(reason="pending: F72 Proxmox CI job")
def test_f72_ci_has_a_proxmox_install_job_beside_validate_and_docker() -> None:
    """PRD 013: "A new job in ci.yml runs the install and update steps"; "the validate and docker
    jobs keep their names"."""
    jobs = _jobs()

    assert {"validate", "docker", "proxmox-install"} <= set(jobs)
    assert "tests/ci/proxmox-install.sh" in jobs["proxmox-install"]


@pytest.mark.skip(reason="pending: F72 Proxmox CI job")
def test_f72_runs_the_install_script_in_a_container_with_systemd() -> None:
    """PRD 013: "in a clean Debian 13 container with systemd, using a source archive of the commit
    under test in place of the downloaded release"."""
    assert_bash_syntax(SCRIPT)
    assert_bash_syntax(SHIM)
    text = SCRIPT.read_text(encoding="utf-8")

    for expected in (
        "--privileged",
        "community-scripts/core",
        "fake-release.func",
        "mealie-manager-install.sh",
        "FUNCTIONS_FILE_PATH",
        "Mealie-Manager",
        "/healthz",
    ):
        assert expected in text, expected
    assert re.search(r"\bgit\b[^\n]*\barchive\b", text)


@pytest.mark.skip(reason="pending: F72 Proxmox CI job")
def test_f72_the_shim_replaces_only_the_release_lookup_and_download() -> None:
    """ADR-028: the shim overrides only the three functions that fetch a release, and the product
    scripts have no test hook."""
    shim = SHIM.read_text(encoding="utf-8")

    defined = re.findall(r"^(?:function\s+)?(\w+)\s*\(\)", shim, re.MULTILINE)

    assert sorted(defined) == [
        "_download_source_tarball",
        "_forge_designated_release",
        "_forge_release_json",
    ]
