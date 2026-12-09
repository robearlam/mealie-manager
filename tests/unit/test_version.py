from importlib.metadata import PackageNotFoundError, version

import pytest

from mealie_manager import version as version_module


def test_get_version_returns_the_installed_version() -> None:
    assert version_module.get_version() == version("mealie-manager")


def test_get_version_falls_back_to_zero_when_not_installed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def missing(name: str) -> str:
        raise PackageNotFoundError(name)

    monkeypatch.setattr(version_module, "version", missing)

    assert version_module.get_version() == "0.0.0"
