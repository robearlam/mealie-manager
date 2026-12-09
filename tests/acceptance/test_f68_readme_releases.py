"""PRD 012 feature 4: the README has a Releases section."""

import re
from pathlib import Path

import pytest

README = Path(__file__).parents[2] / "README.md"


def _sections() -> dict[str, str]:
    """Each ``## `` heading with the text under it, in file order."""
    parts = re.split(r"^## (.+)$", README.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {title.strip(): body for title, body in zip(parts[1::2], parts[2::2], strict=True)}


@pytest.mark.skip(reason="pending: F68 README releases")
def test_f68_releases_follows_deploying_and_covers_the_process() -> None:
    """PRD 012 F4: "A test checks the ## Releases heading comes after ## Deploying, and
    mentions Release, minor, patch and /healthz"."""
    sections = _sections()
    titles = list(sections)

    assert "Releases" in titles
    assert titles.index("Releases") == titles.index("Deploying") + 1
    for word in ("Release", "minor", "patch", "major", "/healthz"):
        assert word in sections["Releases"], word


@pytest.mark.skip(reason="pending: F68 README releases")
def test_f68_releases_names_the_tags_and_the_pin_command() -> None:
    """PRD 012 F4: "The tags you get: X.Y.Z, X.Y and latest. Pin a version with
    deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0"."""
    body = _sections()["Releases"]

    assert "latest" in body
    assert "X.Y.Z" in body
    assert "X.Y" in body
    assert "deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0" in body
    assert "vX.Y.Z" in body
    assert "footer" in body


@pytest.mark.skip(reason="pending: F68 README releases")
def test_f68_published_image_says_only_releases_publish() -> None:
    """PRD 012 F4: "'Published image' text changes to say images are published only by
    releases"; AT-063's words stay."""
    deploying = _sections()["Deploying"]
    published = re.split(r"^### ", deploying, flags=re.MULTILINE)
    image = next(part for part in published if part.startswith("Published image"))

    assert "release" in image.lower()
    for word in ("latest", "sha-", "docker login ghcr.io", "read:packages"):
        assert word in image, word


@pytest.mark.skip(reason="pending: F68 README releases")
def test_f68_every_other_section_stays() -> None:
    """PRD 012 F4: "every other section stays as it is"."""
    titles = list(_sections())

    for title in (
        "Requirements",
        "Environment variables",
        "Running with Docker Compose",
        "Deploying",
        "Allow-listed sites",
        "Backup",
        "Running the tests",
        "Smoke tests",
    ):
        assert title in titles, title
