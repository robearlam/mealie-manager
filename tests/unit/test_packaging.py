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


def test_dockerfile_sets_no_persistent_pretend_version() -> None:
    joined = _read("Dockerfile").replace("\\\n", " ")

    assert not re.search(r"^ENV .*SETUPTOOLS_SCM_PRETEND_VERSION", joined, re.MULTILINE)


def test_image_has_zone_files_and_compose_passes_tz() -> None:
    dockerfile = _read("Dockerfile")
    compose = _read("docker-compose.yml")

    install = re.search(r"^RUN .*apt-get install .*\btzdata\b.*$", dockerfile, re.MULTILINE)
    assert install is not None
    assert install.start() < dockerfile.index("\nUSER app")
    assert re.search(r"^ +# .*\n +TZ: \$\{TZ:-UTC\}$", compose, re.MULTILINE)


def test_compose_requires_the_secret_key_and_mounts_a_data_volume() -> None:
    compose = _read("docker-compose.yml")

    assert "${MEALIE_MANAGER_SECRET_KEY:?" in compose
    assert "manager-data:/data" in compose
    assert re.search(r"image: ghcr\.io/mealie-recipes/mealie:v2\.\d+\.\d+", compose)


def test_ci_pins_the_same_mealie_image_and_requires_contract_tests() -> None:
    pattern = r"ghcr\.io/mealie-recipes/mealie:(\S+)"
    compose_tags = re.findall(pattern, _read("docker-compose.yml"))
    ci = _read(".github/workflows/ci.yml")
    ci_tags = re.findall(pattern, ci)

    assert len(compose_tags) == 1, "docker-compose.yml must name the Mealie image exactly once"
    assert len(ci_tags) == 1, "ci.yml must name the Mealie image exactly once"
    assert compose_tags == ci_tags, "compose and CI must pin the same Mealie tag"
    assert re.fullmatch(r"v\d+\.\d+\.\d+", compose_tags[0]), "Mealie tag must be explicit vN.N.N"
    validate_job = ci[ci.index("  validate:") : ci.index("  docker:")]
    assert "MEALIE_TEST_URL:" in validate_job
    assert 'MEALIE_TEST_REQUIRED: "1"' in validate_job


def test_dockerfile_pins_the_uv_image() -> None:
    dockerfile = _read("Dockerfile")

    tags = re.findall(r"^COPY --from=ghcr\.io/astral-sh/uv:(\S+) ", dockerfile, re.MULTILINE)

    assert len(tags) == 1, "Dockerfile must copy uv from ghcr.io/astral-sh/uv exactly once"
    assert re.fullmatch(r"\d+\.\d+\.\d+", tags[0]), "uv tag must be an explicit x.y.z, not latest"


def test_env_example_has_a_placeholder_key_and_no_real_secret() -> None:
    example = _read(".env.example")

    match = re.search(r"^MEALIE_MANAGER_SECRET_KEY=(.*)$", example, re.MULTILINE)
    assert match is not None
    assert 0 < len(match.group(1).strip()) < 32, "placeholder must be too short to use unchanged"
    assert re.search(r"^# MEALIE_MANAGER_DATA_DIR=", example, re.MULTILINE)


def test_readme_documents_bind_mount_ownership() -> None:
    readme = _read("README.md")

    assert "10001" in readme
    assert "chown" in readme
    assert ".env.example" in readme


def test_browser_tests_do_not_wait_for_networkidle() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in (ROOT / "tests" / "browser").rglob("*.py")
        if "networkidle" in path.read_text(encoding="utf-8")
    ]

    assert offenders == []


def test_readme_documents_the_secret_key_and_compose() -> None:
    readme = _read("README.md")

    assert "MEALIE_MANAGER_SECRET_KEY" in readme
    assert "MEALIE_MANAGER_DATA_DIR" in readme
    assert "docker compose up" in readme
    assert "## Backup" in readme
    assert "MEALIE_TEST_URL" in readme
