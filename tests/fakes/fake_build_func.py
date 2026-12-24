"""A stand-in for community-scripts ``core/build.func`` (ADR-028).

``FakeBuildFunc`` writes a ``core/build.func`` under ``root`` that a ``ct/`` script loads through
``COMMUNITY_SCRIPTS_CORE_DIR``. It creates no container. ``build_container`` records the script's
settings and exported environment; with ``install_fails`` it then fails as a broken install does.
``curl`` is stubbed to fail, so nothing is downloaded.
"""

import shlex
from pathlib import Path

CONTAINER_IP = "192.168.1.50"
INSTALL_ERROR = "The install step failed"

_SETTINGS = (
    "APP",
    "NSAPP",
    "var_cpu",
    "var_ram",
    "var_disk",
    "var_os",
    "var_version",
    "var_arm64",
    "var_unprivileged",
    "var_tags",
)

_BUILD_FUNC = """
header_info() {{ :; }}
variables() {{ NSAPP=$(printf '%s' "$APP" | tr '[:upper:]' '[:lower:]' | tr -d ' '); }}
color() {{ CL="" GN="" YW="" BGN="" INFO="" CREATING="" GATEWAY="" TAB=""; }}
catch_errors() {{ set -e; }}
msg_info() {{ printf '%b\\n' "$*"; }}
msg_ok() {{ printf '%b\\n' "$*"; }}
msg_error() {{ printf '%b\\n' "$*" >&2; }}
start() {{ :; }}
build_container() {{
  for name in {settings}; do
    printf '%s=%s\\n' "$name" "${{!name}}"
  done >{state}/settings
  env >{state}/env
  if [ {fails} = 1 ]; then
    msg_error {error}
    exit 1
  fi
}}
description() {{ IP={ip}; }}
"""


class FakeBuildFunc:
    """The fake shared functions under ``root``; ``env()`` points a ct script at them."""

    def __init__(self, root: Path, *, install_fails: bool = False) -> None:
        self.core_dir = root / "community"
        self.state = root / "state"
        self.bin = root / "bin"
        for folder in (self.core_dir / "core", self.state, self.bin):
            folder.mkdir(parents=True)
        (self.core_dir / "core" / "build.func").write_text(
            _BUILD_FUNC.format(
                settings=" ".join(_SETTINGS),
                state=shlex.quote(str(self.state)),
                fails=int(install_fails),
                error=shlex.quote(INSTALL_ERROR),
                ip=CONTAINER_IP,
            ),
            encoding="utf-8",
        )
        curl = self.bin / "curl"
        curl.write_text("#!/bin/sh\nexit 97\n", encoding="utf-8")
        curl.chmod(0o755)

    def env(self) -> dict[str, str]:
        """A clean environment, so no ``var_*`` of the developer's reaches the script."""
        return {
            "PATH": f"{self.bin}:/usr/bin:/bin",
            "HOME": str(self.state),
            "TERM": "dumb",
            "COMMUNITY_SCRIPTS_CORE_DIR": str(self.core_dir),
        }

    def settings(self) -> dict[str, str]:
        """``APP``, ``NSAPP`` and the ``var_*`` values when the container was built."""
        return self._pairs("settings")

    def exported(self) -> dict[str, str]:
        """The environment a child of the script would inherit."""
        return self._pairs("env")

    def _pairs(self, name: str) -> dict[str, str]:
        lines = (self.state / name).read_text(encoding="utf-8").splitlines()
        return dict(line.split("=", 1) for line in lines if "=" in line)
