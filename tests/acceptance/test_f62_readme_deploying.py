"""PRD 011 feature 4: the README says how to deploy."""

import re
from pathlib import Path

import pytest

README = Path(__file__).parents[2] / "README.md"


def _sections() -> dict[str, str]:
    """Each ``## `` heading with the text under it, in file order."""
    parts = re.split(r"^## (.+)$", README.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {title.strip(): body for title, body in zip(parts[1::2], parts[2::2], strict=True)}


@pytest.mark.skip(reason="pending: F62 README deploying")
def test_f62_deploying_follows_docker_compose_and_names_the_three_ways() -> None:
    """PRD 011 F4: "README.md has the ## Deploying heading after ## Running with Docker Compose,
    and mentions deploy/docker/deploy.sh, deploy/proxmox/create-lxc.sh and
    ghcr.io/robearlam/mealie-manager"."""
    sections = _sections()
    titles = list(sections)

    assert "Deploying" in titles
    assert titles.index("Deploying") == titles.index("Running with Docker Compose") + 1
    for name in (
        "deploy/docker/deploy.sh",
        "deploy/proxmox/create-lxc.sh",
        "ghcr.io/robearlam/mealie-manager",
    ):
        assert name in sections["Deploying"]


@pytest.mark.skip(reason="pending: F62 README deploying")
def test_f62_deploying_has_the_three_subsections() -> None:
    """PRD 011 F4: the subsections "Published image" (login with read:packages), "Docker host"
    and "Proxmox VE LXC" (create, static IP, update and backup)."""
    parts = re.split(r"^### (.+)$", _sections()["Deploying"], flags=re.MULTILINE)
    subsections = dict(zip((title.strip() for title in parts[1::2]), parts[2::2], strict=True))

    assert list(subsections) == ["Published image", "Docker host", "Proxmox VE LXC"]
    published = subsections["Published image"]
    for text in ("latest", "sha-", "docker login ghcr.io", "read:packages"):
        assert text in published
    docker = subsections["Docker host"]
    for text in ("deploy/docker/deploy.sh", "MEALIE_MANAGER_SECRET_KEY", "mealie-manager.env"):
        assert text in docker
    proxmox = subsections["Proxmox VE LXC"]
    for text in (
        "deploy/proxmox/create-lxc.sh",
        "--gateway",
        "--update",
        "/etc/mealie-manager/env",
        "/var/lib/mealie-manager",
    ):
        assert text in proxmox


@pytest.mark.skip(reason="pending: F62 README deploying")
def test_f62_existing_sections_stay() -> None:
    """PRD 011: "The README gains new sections (Feature 4), and its existing sections stay as
    they are"."""
    existing = [
        "Requirements",
        "Environment variables",
        "Running with Docker Compose",
        "Allow-listed sites",
        "Backup",
        "Running the tests",
        "Smoke tests",
    ]

    assert [title for title in _sections() if title in existing] == existing
