"""PRD 013 features 1 and 2: the community-style Proxmox installer (ADR-028).

Replaces AT-062 and AT-068. ``ct/mealie-manager.sh`` runs only against ``FakeBuildFunc``; the
install script is read, never run (the ``proxmox-install`` CI job runs it).
"""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import (
    ROOT,
    assert_bash_syntax,
    assert_shellcheck_clean,
    run_script,
)
from tests.fakes.fake_build_func import CONTAINER_IP, INSTALL_ERROR, FakeBuildFunc

CT = ROOT / "ct" / "mealie-manager.sh"
INSTALL = ROOT / "install" / "mealie-manager-install.sh"
RAW = "https://raw.githubusercontent.com/robearlam/mealie-manager/main"
BLOCK = re.compile(
    r"^# >>> mealie-manager repository \(delete this block for the community PR\) >>>$\n"
    r"(.*?)^# <<<[^\n]*$\n",
    re.MULTILINE | re.DOTALL,
)


def _text(script: Path) -> str:
    return script.read_text(encoding="utf-8")


def _code(script: Path) -> str:
    """The script without its comment lines."""
    return "\n".join(
        line for line in _text(script).splitlines() if not line.lstrip().startswith("#")
    )


def _run_ct(
    tmp_path: Path, *, install_fails: bool = False
) -> tuple[subprocess.CompletedProcess[str], FakeBuildFunc]:
    fake = FakeBuildFunc(tmp_path / "fake", install_fails=install_fails)
    work = tmp_path / "work"
    work.mkdir()
    return run_script(CT, env=fake.env(), cwd=work), fake


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_the_old_script_is_gone_and_both_new_scripts_are_clean() -> None:
    """PRD 013 C1 and F1: "deploy/proxmox/ no longer exists"; "Two scripts"; shellcheck "checks
    both new scripts in the test suite"."""
    assert not (ROOT / "deploy" / "proxmox").exists()
    for script in (CT, INSTALL):
        assert_bash_syntax(script)
        assert_shellcheck_clean(script)
        assert os.access(script, os.X_OK), f"{script} is not executable"
        assert "8000" not in _text(script)


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_default_container(tmp_path: Path) -> None:
    """PRD 013 F1: "unprivileged, Debian 13, 2 CPU cores, 2048 MB memory, 6 GB disk, hostname
    mealie-manager, DHCP, amd64 only"."""
    result, fake = _run_ct(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    settings = fake.settings()
    assert settings["APP"] == "Mealie-Manager"
    assert settings["NSAPP"] == "mealie-manager"
    for name, value in (
        ("var_cpu", "2"),
        ("var_ram", "2048"),
        ("var_disk", "6"),
        ("var_os", "debian"),
        ("var_version", "13"),
        ("var_arm64", "no"),
        ("var_unprivileged", "1"),
    ):
        assert settings[name] == value, name


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_finishes_with_the_url_on_6325(tmp_path: Path) -> None:
    """PRD 013 F1: "Completed successfully! Mealie Manager setup has been successfully
    initialized! Access it using the following URL: http://192.168.1.50:6325"."""
    result, _ = _run_ct(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    assert "Completed successfully!" in lines
    assert lines[-3:] == [
        "Mealie Manager setup has been successfully initialized!",
        "Access it using the following URL:",
        f"http://{CONTAINER_IP}:6325",
    ]


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_a_failed_install_prints_no_url(tmp_path: Path) -> None:
    """PRD 013 F1: "The install step fails ... the script stops with the shared scripts' error
    message, and never prints a URL"."""
    result, _ = _run_ct(tmp_path, install_fails=True)

    assert result.returncode != 0
    assert INSTALL_ERROR in result.stderr
    assert "http://" not in result.stdout + result.stderr
    assert "Completed successfully" not in result.stdout


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_one_marked_block_points_at_this_repository(tmp_path: Path) -> None:
    """PRD 013 F1: the install script comes from robearlam/mealie-manager, "kept in one clearly
    marked block, so that deleting the block is the only change needed"."""
    result, fake = _run_ct(tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    exported = fake.exported()
    assert exported["COMMUNITY_SCRIPTS_URL"] == RAW
    assert exported["COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL"] == "1"
    text = _text(CT)
    blocks = BLOCK.findall(text)
    assert len(blocks) == 1
    rest = BLOCK.sub("", text)
    assert "COMMUNITY_SCRIPTS_URL" not in rest
    assert "COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL" not in rest


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_shared_functions_are_loaded_and_not_copied() -> None:
    """PRD 013 F1: "Both use the community repository's own shared functions, loaded from that
    repository at run time. They are not copied into this one"."""
    assert "community-scripts/core/main" in _text(CT)
    assert 'source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"' in _text(INSTALL)
    shared = (
        "msg_info|msg_ok|msg_error|catch_errors|header_info|build_container|setup_uv|"
        "fetch_and_deploy_gh_release|check_for_gh_release"
    )
    for script in (CT, INSTALL):
        assert not re.search(rf"^\s*(function\s+)?({shared})\s*\(\)", _text(script), re.MULTILINE)


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_installs_the_latest_release_natively_like_the_dockerfile() -> None:
    """PRD 013 F2: "the latest GitHub release ... from its source tarball"; "uv sync --locked
    --no-dev"; "The uv version is the one named in the Dockerfile of the release"; "Docker is not
    installed or used"."""
    code = _code(INSTALL)

    assert re.search(
        r'fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"', code
    )
    for text in (
        "astral-sh/uv",
        "Dockerfile",
        "UV_VERSION=",
        'PYTHON_VERSION="3.12"',
        "UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python",
        "uv sync --locked --no-dev",
        "SETUPTOOLS_SCM_PRETEND_VERSION=",
        "chown -R root:root",
    ):
        assert text in code, text
    pinned = re.search(r"ghcr\.io/astral-sh/uv:(\d+\.\d+\.\d+)", _text(ROOT / "Dockerfile"))
    assert pinned is not None
    assert pinned.group(1) not in _text(INSTALL) + _text(CT)
    assert not re.search(r"\bdocker\b", code)


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_service_runs_as_its_own_user_with_hardening() -> None:
    """PRD 013 F2: a systemd service under a dedicated user on 0.0.0.0:6325; "The start command
    matches the Dockerfile's CMD apart from the install folder"; the hardening lines."""
    text = _text(INSTALL)
    cmd = re.search(r"^CMD (\[.*\])$", _text(ROOT / "Dockerfile"), re.MULTILINE)
    assert cmd is not None
    words = json.loads(cmd.group(1))
    words[0] = words[0].replace("/app/", "/opt/mealie-manager/")

    lines = text.splitlines()
    for expected in (
        "User=mealie-manager",
        "EnvironmentFile=/etc/mealie-manager/env",
        "WorkingDirectory=/opt/mealie-manager",
        "ExecStart=" + " ".join(words),
        "Restart=on-failure",
        "NoNewPrivileges=true",
        "ProtectSystem=strict",
        "ReadWritePaths=/var/lib/mealie-manager",
        "PrivateTmp=true",
        "WantedBy=multi-user.target",
    ):
        assert expected in lines, expected
    assert "--port 6325" in text
    assert re.search(r"useradd .*--system.*nologin.* mealie-manager", text)
    assert re.search(r"systemctl enable .*--now.* mealie-manager", text)
    assert "/healthz" in text
    assert re.search(r"\b60\b", text)


@pytest.mark.skip(reason="pending: F70 Proxmox installer")
def test_f70_private_env_file_with_a_key_that_is_never_held_or_passed() -> None:
    """PRD 013 F2: the env file is "root:mealie-manager, mode 0640"; the key is random, "never
    printed or logged, and never passed as a command argument"."""
    code = _code(INSTALL)

    for text in (
        "/etc/mealie-manager/env",
        "root:mealie-manager",
        "MEALIE_MANAGER_SECRET_KEY=",
        "MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager",
        "TZ=",
        "/etc/timezone",
        "/dev/urandom",
        "umask 077",
    ):
        assert text in code, text
    assert re.search(r"\b0?640\b", code)
    assert not re.search(r"\w+=[\"']?(\$\(|`)[^\n]*/dev/urandom", code)
    assert not re.search(r"\$\{?MEALIE_MANAGER_SECRET_KEY", code)
