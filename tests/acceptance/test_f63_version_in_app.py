"""PRD 012 feature 1: the version comes from git tags, and the app shows it (ADR-027)."""

import re
import tomllib
from importlib.metadata import version as installed_version
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mealie_manager.config import Settings
from mealie_manager.main import Overrides, create_app
from tests.acceptance.helpers import page, set_password

ROOT = Path(__file__).resolve().parents[2]
SECRET = "test-secret-key-0123456789-abcdefghijklmnop"


def _app_with_version(tmp_path: Path, shown: str) -> FastAPI:
    """An app whose version function is stubbed through ``Overrides.app_version`` (ADR-027)."""
    overrides: Any = Overrides  # the field is added by the delivering task
    settings = Settings(secret_key=SECRET, data_dir=tmp_path / "data")
    return create_app(settings, overrides(app_version=shown))


def _dockerfile_lines() -> list[str]:
    """Dockerfile instructions with their ``\\`` continuation lines joined."""
    text = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    return [" ".join(line.split()) for line in text.replace("\\\n", " ").splitlines()]


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_login_footer_and_healthz_show_the_stubbed_version(tmp_path: Path) -> None:
    """PRD 012 F1: "With the app's version function stubbed to return 9.9.9, GET /login shows
    Mealie Manager 9.9.9 in [data-testid="app-version"], and GET /healthz returns
    {"status": "ok", "version": "9.9.9"}"."""
    client = TestClient(_app_with_version(tmp_path, "9.9.9"))

    health = client.get("/healthz")
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "version": "9.9.9"}

    login = client.get("/login", follow_redirects=True)
    footer = page(login).one("app-version")
    assert footer.tag == "footer"
    assert footer.text == "Mealie Manager 9.9.9"


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_every_page_has_the_footer_including_setup_and_signed_in_pages(
    tmp_path: Path,
) -> None:
    """PRD 012 F1: "Every page that extends base.html, the login and setup pages included, gets
    a footer"."""
    client = TestClient(_app_with_version(tmp_path, "9.9.9"))

    setup = client.get("/setup")
    assert page(setup).text("app-version") == "Mealie Manager 9.9.9"

    assert set_password(client).status_code in (200, 303)
    after = client.get("/", follow_redirects=True)
    assert page(after).text("app-version") == "Mealie Manager 9.9.9"


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_unstubbed_footer_equals_the_installed_version(client: TestClient) -> None:
    """PRD 012 F1: "Unstubbed, the footer equals importlib.metadata.version("mealie-manager")"."""
    response = client.get("/login", follow_redirects=True)

    assert (
        page(response).text("app-version")
        == f"Mealie Manager {installed_version('mealie-manager')}"
    )
    assert client.get("/healthz").json() == {
        "status": "ok",
        "version": installed_version("mealie-manager"),
    }


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_version_is_read_once_at_startup(app: FastAPI) -> None:
    """PRD 012 F1: "At startup the app reads its version once"; ADR-027 keeps it as
    app.state.app_version."""
    assert app.state.app_version == installed_version("mealie-manager")


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_pyproject_takes_its_version_from_git_tags() -> None:
    """PRD 012 F1: "pyproject.toml has dynamic = ["version"], no static version, hatch-vcs in
    the build requirements and source = "vcs"", with a fallback of 0.0.0."""
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert config["project"]["dynamic"] == ["version"]
    assert "version" not in config["project"]
    requires = [
        re.split(r"[<>=!~ ]", item, maxsplit=1)[0] for item in config["build-system"]["requires"]
    ]
    assert "hatch-vcs" in requires
    assert "hatchling" in requires
    version = config["tool"]["hatch"]["version"]
    assert version["source"] == "vcs"
    assert version["raw-options"]["fallback_version"] == "0.0.0"


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_dockerfile_passes_the_version_to_both_uv_syncs() -> None:
    """PRD 012 F1: "the Dockerfile declares ARG APP_VERSION before the first uv sync, and uses
    it in SETUPTOOLS_SCM_PRETEND_VERSION for both uv sync steps"; it sets the OCI version
    label."""
    lines = _dockerfile_lines()
    syncs = [number for number, line in enumerate(lines) if "uv sync" in line]
    args = [number for number, line in enumerate(lines) if line.startswith("ARG APP_VERSION")]

    assert len(syncs) == 2
    assert len(args) == 1
    assert args[0] < syncs[0]
    assert lines[args[0]] == "ARG APP_VERSION=0.0.0"
    for number in syncs:
        assert re.search(
            r"SETUPTOOLS_SCM_PRETEND_VERSION=\"?\$\{?APP_VERSION\}?\"?\s", lines[number]
        )
    assert any(
        line.startswith("LABEL") and "org.opencontainers.image.version" in line for line in lines
    )


@pytest.mark.skip(reason="pending: F63 version in the app")
def test_f63_dockerignore_still_leaves_out_git() -> None:
    """PRD 012 F1: "The .dockerignore keeps leaving out .git"."""
    entries = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert ".git" in [entry.strip().rstrip("/") for entry in entries]
