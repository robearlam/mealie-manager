"""Static facts of the packaging; the real build and health check run in CI (ADR-001)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def test_dockerfile_runs_one_non_root_uvicorn_worker_with_a_data_volume() -> None:
    dockerfile = _read("Dockerfile")

    assert dockerfile.startswith("FROM python:3.12-slim")
    assert re.search(r"^USER app$", dockerfile, re.MULTILINE)
    assert re.search(r"^VOLUME /data$", dockerfile, re.MULTILINE)
    assert re.search(r"^EXPOSE 8000$", dockerfile, re.MULTILINE)
    assert "MEALIE_MANAGER_DATA_DIR=/data" in dockerfile
    cmd = re.search(r"^CMD (\[.*\])$", dockerfile, re.MULTILINE)
    assert cmd is not None
    assert "--factory" in cmd.group(1)
    assert "mealie_manager.main:create_app" in cmd.group(1)
    assert "--workers" not in cmd.group(1)


def test_dockerfile_has_a_healthcheck_on_healthz() -> None:
    dockerfile = _read("Dockerfile")

    healthcheck = re.search(r"^HEALTHCHECK .*$", dockerfile, re.MULTILINE)
    assert healthcheck is not None
    assert "/healthz" in healthcheck.group(0)


def test_compose_requires_the_secret_key_and_mounts_a_data_volume() -> None:
    compose = _read("docker-compose.yml")

    assert "${MEALIE_MANAGER_SECRET_KEY:?" in compose
    assert "manager-data:/data" in compose
    assert re.search(r"image: ghcr\.io/mealie-recipes/mealie:v2\.\d+\.\d+", compose)


def test_readme_documents_the_secret_key_and_compose() -> None:
    readme = _read("README.md")

    assert "MEALIE_MANAGER_SECRET_KEY" in readme
    assert "MEALIE_MANAGER_DATA_DIR" in readme
    assert "docker compose up" in readme
    assert "## Backup" in readme
    assert "MEALIE_TEST_URL" in readme
