"""PRD 011 feature 3: deploy/proxmox/create-lxc.sh creates or upgrades an LXC (ADR-026).

The script is only run with --help, a bad option or --dry-run, against a stand-in host.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.acceptance.deploy_helpers import (
    ROOT,
    assert_bash_syntax,
    assert_shellcheck_clean,
    run_script,
)
from tests.fakes.fake_host import HOST_TIMEZONE, SHORT_SHA, FakeHost

SCRIPT = ROOT / "deploy" / "proxmox" / "create-lxc.sh"
TEMPLATE = "local:vztmpl/debian-12-standard_12.0-1_amd64.tar.zst"
STATIC_IP = ("--ip", "192.168.1.50/24", "--gateway", "192.168.1.1")
OPTIONS = (
    "--ctid",
    "--hostname",
    "--storage",
    "--template-storage",
    "--bridge",
    "--ip",
    "--gateway",
    "--cores",
    "--memory",
    "--disk",
    "--port",
    "--tz",
    "--dry-run",
    "--help",
    "--update",
)


def _uv_version(dockerfile: Path) -> str:
    match = re.search(r"ghcr\.io/astral-sh/uv:(\d+\.\d+\.\d+)", dockerfile.read_text("utf-8"))
    assert match is not None
    return match.group(1)


def _run(
    tmp_path: Path, *args: str, dirty: bool = False, script: Path = SCRIPT
) -> tuple[subprocess.CompletedProcess[str], FakeHost]:
    host = FakeHost(tmp_path / "host", dirty=dirty)
    work = tmp_path / "work"
    work.mkdir()
    result = run_script(script, *args, env=host.env(), cwd=work)
    assert list(work.iterdir()) == []
    return result, host


def _dry_run(tmp_path: Path, *args: str) -> list[str]:
    result, host = _run(tmp_path, "--dry-run", *args)
    assert result.returncode == 0, result.stderr
    for command in ("pct", "pveam", "pvesh"):
        assert host.calls(command) == []
    return result.stdout.splitlines()


def _index(lines: list[str], *parts: str) -> int:
    """The first printed command that holds every one of ``parts``."""
    for number, line in enumerate(lines):
        if line.startswith("+ ") and all(part in line for part in parts):
            return number
    raise AssertionError(f"no command holds {parts}")


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_script_passes_bash_syntax_check() -> None:
    """PRD 011 F3: "bash -n passes"."""
    assert_bash_syntax(SCRIPT)


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_script_passes_shellcheck() -> None:
    """PRD 011 F3: "shellcheck reports nothing"."""
    assert_shellcheck_clean(SCRIPT)


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_help_prints_the_usage(tmp_path: Path) -> None:
    """PRD 011 F3: "--help prints the usage above and exits 0"."""
    result, _ = _run(tmp_path, "--help")

    assert result.returncode == 0
    assert "create-lxc.sh" in result.stdout
    for option in OPTIONS:
        assert option in result.stdout


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_unknown_option_prints_the_usage_to_stderr(tmp_path: Path) -> None:
    """PRD 011 F3: "An unknown option exits 2 with the usage on stderr"."""
    result, _ = _run(tmp_path, "--nope")

    assert result.returncode == 2
    assert "create-lxc.sh" in result.stderr
    assert "--update" in result.stderr


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dry_run_with_a_static_ip_creates_starts_and_pushes(tmp_path: Path) -> None:
    """PRD 011 F3: "--dry-run --ctid 123 --ip 192.168.1.50/24 --gateway 192.168.1.1 prints a
    + pct create 123 ... line ... then + pct start 123, then a pct push 123 of the source
    archive"."""
    lines = _dry_run(tmp_path, "--ctid", "123", *STATIC_IP, "--tz", "Europe/London")

    create = _index(lines, f"+ pct create 123 {TEMPLATE} ")
    for option in (
        "--hostname mealie-manager",
        "--cores 2",
        "--memory 1024",
        "--swap 512",
        "--rootfs local-lvm:4",
        "--net0 name=eth0,bridge=vmbr0,ip=192.168.1.50/24,gw=192.168.1.1",
        "--unprivileged 1",
        "--features nesting=1",
        "--onboot 1",
        "--timezone Europe/London",
    ):
        assert option in lines[create]
    start = lines.index("+ pct start 123")
    push = _index(lines, "+ pct push 123 ", ".tar.gz")
    assert create < start < push
    assert _index(lines, "archive", "--format=tar.gz", "HEAD") < push


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dry_run_defaults_to_id_100_dhcp_and_the_host_time_zone(tmp_path: Path) -> None:
    """PRD 011 F3: "A dry run ... uses 100 when no --ctid is given"; --ip defaults to dhcp and
    --tz to timedatectl's time zone."""
    lines = _dry_run(tmp_path)

    create = lines[_index(lines, f"+ pct create 100 {TEMPLATE} ")]
    assert "--net0 name=eth0,bridge=vmbr0,ip=dhcp " in create
    assert "gw=" not in create
    assert f"--timezone {HOST_TIMEZONE}" in create


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_static_ip_without_a_gateway_is_a_usage_error(tmp_path: Path) -> None:
    """PRD 011 F3: "--dry-run --ip 192.168.1.50/24 (no gateway) exits 2 with --gateway is
    required with a static --ip."."""
    result, _ = _run(tmp_path, "--dry-run", "--ip", "192.168.1.50/24")

    assert result.returncode == 2
    assert "--gateway is required with a static --ip." in result.stdout + result.stderr
    assert "pct create" not in result.stdout


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dry_run_installs_natively_and_starts_the_service(tmp_path: Path) -> None:
    """PRD 011 F3 Create steps 5 to 8: the packages, the system user, uv, the source, the
    private env file, the data folder and the service."""
    lines = _dry_run(tmp_path, "--ctid", "123")

    _index(lines, "pct exec 123 -- ", "ca-certificates curl tzdata")
    _index(lines, "pct exec 123 -- ", "useradd", "--system", "nologin", "mealie-manager")
    _index(lines, "pct exec 123 -- ", f"astral.sh/uv/{_uv_version(ROOT / 'Dockerfile')}/")
    _index(lines, "UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python", "uv sync --locked --no-dev")
    _index(lines, "chown -R root:root /opt/mealie-manager")
    _index(lines, "640", "/etc/mealie-manager/env")
    _index(lines, "750", "/var/lib/mealie-manager")
    _index(lines, "pct push 123 ", "/etc/systemd/system/mealie-manager.service")
    _index(lines, "systemctl enable --now mealie-manager")
    assert not any("docker" in line for line in lines if line.startswith("+ "))


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dry_run_shows_the_unit_and_env_file_without_a_key(tmp_path: Path) -> None:
    """PRD 011 F3: "It checks the User, EnvironmentFile, ExecStart (matching the Dockerfile's
    CMD apart from the port) and hardening lines"; "The script never prints the secret key"."""
    lines = _dry_run(tmp_path, "--port", "9123", "--tz", "Europe/London")

    cmd = re.search(r"^CMD (\[.*\])$", (ROOT / "Dockerfile").read_text("utf-8"), re.MULTILINE)
    assert cmd is not None
    words = json.loads(cmd.group(1))
    words[0] = words[0].replace("/app/", "/opt/mealie-manager/")
    words[words.index("--port") + 1] = "9123"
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
        "MEALIE_MANAGER_SECRET_KEY=<generated>",
        "MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager",
        "TZ=Europe/London",
    ):
        assert expected in lines
    assert not re.search(r"[0-9a-f]{64}", "\n".join(lines))


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_uv_version_is_read_from_the_dockerfile(tmp_path: Path) -> None:
    """PRD 011 F3: "A test checks that the uv version the script installs is read from the
    Dockerfile, so the two can't drift"."""
    checkout = tmp_path / "checkout"
    script = checkout / "deploy" / "proxmox" / "create-lxc.sh"
    script.parent.mkdir(parents=True)
    shutil.copy(SCRIPT, script)
    version = _uv_version(ROOT / "Dockerfile")
    dockerfile = (ROOT / "Dockerfile").read_text("utf-8")
    (checkout / "Dockerfile").write_text(dockerfile.replace(version, "9.8.7"), "utf-8")

    result, _ = _run(tmp_path, "--dry-run", script=script)

    assert result.returncode == 0, result.stderr
    assert "astral.sh/uv/9.8.7/" in result.stdout
    assert version not in SCRIPT.read_text("utf-8")


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dirty_tree_is_reported(tmp_path: Path) -> None:
    """PRD 011 F3: "it prints Deploying commit <short sha>; uncommitted changes are not
    included. when the tree is dirty"."""
    result, _ = _run(tmp_path, "--dry-run", dirty=True)

    assert result.returncode == 0, result.stderr
    notice = f"Deploying commit {SHORT_SHA}; uncommitted changes are not included."
    assert notice in result.stdout + result.stderr


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_clean_tree_prints_no_notice(tmp_path: Path) -> None:
    """PRD 011 F3: the uncommitted-changes notice is for a dirty tree only."""
    result, _ = _run(tmp_path, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert "uncommitted changes" not in result.stdout + result.stderr


@pytest.mark.skip(reason="pending: F61 proxmox LXC script")
def test_f61_dry_run_update_replaces_the_code_and_keeps_key_and_data(tmp_path: Path) -> None:
    """PRD 011 F3: "--dry-run --update 123 prints a pct push 123, uv sync --locked --no-dev and
    systemctl restart mealie-manager, and no pct create, and nothing that writes
    /etc/mealie-manager/env"."""
    lines = _dry_run(tmp_path, "--update", "123")

    push = _index(lines, "+ pct push 123 ", ".tar.gz")
    sync = _index(lines, "uv sync --locked --no-dev")
    restart = _index(lines, "systemctl restart mealie-manager")
    assert push < sync < restart
    output = "\n".join(lines)
    assert "pct create" not in output
    assert "/etc/mealie-manager" not in output
    assert "/var/lib/mealie-manager" not in output
    assert "MEALIE_MANAGER_SECRET_KEY" not in output
