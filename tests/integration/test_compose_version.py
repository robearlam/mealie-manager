"""docker-compose.yml passes APP_VERSION to the Dockerfile build (ADR-027)."""

import re

from tests.acceptance.deploy_helpers import ROOT


def _manager_service() -> str:
    text = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    match = re.search(r"^  mealie-manager:\n(.*?)(?=^\S|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match is not None
    return match.group(1)


def test_compose_build_passes_the_version_with_a_default() -> None:
    service = _manager_service()

    pattern = (
        r"^    build:\n      context: \.\n      args:\n"
        r"        APP_VERSION: \$\{APP_VERSION:-0\.0\.0\}\n"
    )
    assert re.search(pattern, service, re.MULTILINE) is not None
