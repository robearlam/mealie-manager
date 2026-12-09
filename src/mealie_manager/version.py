"""The app's version, read from the installed package metadata (PRD 012 F1, ADR-027)."""

from importlib.metadata import PackageNotFoundError, version

DISTRIBUTION = "mealie-manager"
FALLBACK_VERSION = "0.0.0"


def get_version() -> str:
    """Return the installed package version, or 0.0.0 when not installed (PRD 012 F1)."""
    try:
        return version(DISTRIBUTION)
    except PackageNotFoundError:
        return FALLBACK_VERSION
