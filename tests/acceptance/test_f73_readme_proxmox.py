"""PRD 013 change 2 and feature 4: the README for the new installer.

Replaces AT-063's ``test_f62_deploying_follows_docker_compose_and_names_the_three_ways`` and
``test_f62_deploying_has_the_three_subsections``, and AT-069's
``test_f68_published_image_says_only_releases_publish``.
"""

import re

import pytest

from tests.acceptance.deploy_helpers import ROOT

README = ROOT / "README.md"
COMMAND = (
    'bash -c "$(curl -fsSL '
    'https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"'
)


def _sections() -> dict[str, str]:
    """Each ``## `` heading with the text under it, in file order."""
    parts = re.split(r"^## (.+)$", README.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {title.strip(): body for title, body in zip(parts[1::2], parts[2::2], strict=True)}


def _deploying() -> tuple[str, dict[str, str]]:
    """The introduction of Deploying and its ``### `` subsections."""
    parts = re.split(r"^### (.+)$", _sections()["Deploying"], flags=re.MULTILINE)
    titles = (title.strip() for title in parts[1::2])
    return parts[0], dict(zip(titles, parts[2::2], strict=True))


@pytest.mark.skip(reason="pending: F73 README for the installer")
def test_f73_deploying_names_the_three_ways() -> None:
    """PRD 013 C2: Deploying expects "ct/mealie-manager.sh instead of
    deploy/proxmox/create-lxc.sh" and keeps its place after Running with Docker Compose."""
    sections = _sections()
    titles = list(sections)

    assert titles.index("Deploying") == titles.index("Running with Docker Compose") + 1
    for name in (
        "deploy/docker/deploy.sh",
        "ct/mealie-manager.sh",
        "ghcr.io/robearlam/mealie-manager",
    ):
        assert name in sections["Deploying"]


@pytest.mark.skip(reason="pending: F73 README for the installer")
def test_f73_only_the_docker_host_script_needs_a_checkout() -> None:
    """PRD 013 C2: "The introduction to ## Deploying says that only the Docker host script needs a
    checkout"."""
    intro, subsections = _deploying()

    assert list(subsections) == ["Published image", "Docker host", "Proxmox VE LXC"]
    assert "checkout" in intro
    assert "Docker host" in intro
    assert "Run the scripts from a checkout" not in " ".join(intro.split())
    docker = subsections["Docker host"]
    for text in ("deploy/docker/deploy.sh", "MEALIE_MANAGER_SECRET_KEY", "mealie-manager.env"):
        assert text in docker


@pytest.mark.skip(reason="pending: F73 README for the installer")
def test_f73_published_image_needs_no_login() -> None:
    """PRD 013 C2: "a reader following 'Published image' sees docker pull
    ghcr.io/robearlam/mealie-manager:latest with no login step"; releases still publish."""
    image = _deploying()[1]["Published image"]

    assert "release" in image.lower()
    for text in ("latest", "sha-", "docker pull ghcr.io/robearlam/mealie-manager:latest"):
        assert text in image, text
    for text in ("docker login ghcr.io", "read:packages"):
        assert text not in README.read_text(encoding="utf-8"), text


@pytest.mark.skip(reason="pending: F73 README for the installer")
def test_f73_proxmox_section_covers_the_installer() -> None:
    """PRD 013 F4: the command, the default size, where things live, update, backup, admin
    password and HTTPS, install statistics and Mealie's network address."""
    proxmox = _deploying()[1]["Proxmox VE LXC"]

    for text in (
        COMMAND,
        "/opt/mealie-manager",
        "/var/lib/mealie-manager",
        "/etc/mealie-manager/env",
        "6325",
        "`update`",
        "admin password",
        "HTTPS",
        "http://192.168.1.40:9000",
        "http://mealie:9000",
        "statistics",
    ):
        assert text in proxmox, text
    for pattern in (r"2 (CPU )?cores", r"2048 ?MB", r"6 ?GB", r"(?i)back(ing)? ?up"):
        assert re.search(pattern, proxmox), pattern
    assert "create-lxc.sh" not in README.read_text(encoding="utf-8")


@pytest.mark.skip(reason="pending: F73 README for the installer")
def test_f73_port_8000_appears_only_in_the_upgrade_note() -> None:
    """PRD 013 Compatibility: "one line that the default port was 8000 before this change, and
    that --port 8000 keeps the old address"."""
    lines = [line for line in README.read_text(encoding="utf-8").splitlines() if "8000" in line]

    assert len(lines) == 1
    assert "--port 8000" in lines[0]
    assert lines[0] in _deploying()[1]["Docker host"].splitlines()
