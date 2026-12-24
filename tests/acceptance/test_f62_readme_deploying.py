"""PRD 011 feature 4: the README says how to deploy."""

import re
from pathlib import Path

README = Path(__file__).parents[2] / "README.md"


def _sections() -> dict[str, str]:
    """Each ``## `` heading with the text under it, in file order."""
    parts = re.split(r"^## (.+)$", README.read_text(encoding="utf-8"), flags=re.MULTILINE)
    return {title.strip(): body for title, body in zip(parts[1::2], parts[2::2], strict=True)}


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
