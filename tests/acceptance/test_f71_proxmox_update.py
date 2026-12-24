"""PRD 013 feature 3: updating, with a fallback to the previous version (ADR-028).

``update_script`` writes to ``/opt`` and ``/var/lib``, so no test runs it: these read the ct
script, and the ``proxmox-install`` CI job exercises the behaviour.
"""

import re

import pytest

from tests.acceptance.deploy_helpers import ROOT

CT = ROOT / "ct" / "mealie-manager.sh"


def _text() -> str:
    return CT.read_text(encoding="utf-8")


def _update_script() -> str:
    match = re.search(
        r"^(?:function )?update_script\(\) \{\n(.*?)^\}", _text(), re.MULTILINE | re.DOTALL
    )
    assert match is not None, "update_script is missing"
    return match.group(1)


@pytest.mark.skip(reason="pending: F71 Proxmox update")
def test_f71_checks_for_a_newer_release_first() -> None:
    """PRD 013 F3: "Already on the latest release → it says so and changes nothing"."""
    body = _update_script()

    for text in (
        "header_info",
        "check_container_storage",
        "check_container_resources",
        "Installation Found",
    ):
        assert text in body, text
    assert re.search(r'check_for_gh_release "mealie-manager" "robearlam/mealie-manager"', body)


@pytest.mark.skip(reason="pending: F71 Proxmox update")
def test_f71_backs_up_and_keeps_the_previous_version() -> None:
    """PRD 013 F3: "stop the service, copy the database to a backup beside it"; "the previous
    version is kept until the new one is confirmed working"."""
    text = _text()

    for expected in (
        "systemctl stop mealie-manager",
        "mealie-manager.db",
        ".backup",
        "-wal",
        "-journal",
        "cp -p",
        "/opt/mealie-manager.previous",
        "systemctl start mealie-manager",
    ):
        assert expected in text, expected


@pytest.mark.skip(reason="pending: F71 Proxmox update")
def test_f71_builds_the_new_release_as_the_install_does() -> None:
    """PRD 013 F2 and F3: the new release is built with its own Dockerfile's uv version and its
    release version."""
    text = _text()

    for expected in (
        "astral-sh/uv",
        "UV_VERSION=",
        "UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python",
        "uv sync --locked --no-dev",
        "SETUPTOOLS_SCM_PRETEND_VERSION=",
    ):
        assert expected in text, expected


@pytest.mark.skip(reason="pending: F71 Proxmox update")
def test_f71_falls_back_and_says_which_version_is_running() -> None:
    """PRD 013 F3: "its /healthz page doesn't answer within 60 seconds" → the previous version and
    database are restored, with an error such as "Update to v0.3.0 failed: v0.2.0 has been
    restored and is running"."""
    text = _text()

    assert "/healthz" in text
    assert re.search(r"\b60\b", text)
    assert re.search(r"Update to \S+ failed: \S+ has been restored and is running", text)
    assert "trap - ERR" in text


@pytest.mark.skip(reason="pending: F71 Proxmox update")
def test_f71_an_update_never_touches_the_env_file_or_the_unit() -> None:
    """PRD 013 F3: "/etc/mealie-manager/env is never changed, so the stored Mealie and AI provider
    keys stay readable"."""
    _update_script()
    text = _text()

    assert "/etc/mealie-manager" not in text
    assert "/etc/systemd" not in text
    assert "MEALIE_MANAGER_SECRET_KEY" not in text
