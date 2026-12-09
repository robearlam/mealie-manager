"""A stand-in for the host the deployment scripts run on (ADR-026).

``FakeHost`` writes stub commands into a folder that goes first on ``PATH``. Each stub logs its
arguments. ``docker`` keeps the containers it has been told to run, and serves no health check.
``git`` and ``timedatectl`` answer the read-only lookups. ``pct``, ``pveam`` and ``pvesh`` fail:
no test may reach them. ``sudo`` and ``chown`` only record, so no test changes ownership.
"""

import json
import os
import shutil
import sys
from pathlib import Path

SHORT_SHA = "abc1234"
HOST_TIMEZONE = "Europe/Paris"

_COMMANDS = ("docker", "sudo", "chown", "git", "timedatectl", "pct", "pveam", "pvesh")

# Tools a script may need before it finds that Docker is missing.
_BASIC_TOOLS = (
    "bash",
    "basename",
    "cat",
    "chmod",
    "date",
    "dirname",
    "env",
    "grep",
    "head",
    "hostname",
    "id",
    "mkdir",
    "od",
    "sed",
    "tr",
    "uname",
)

_STUB = """#!{python}
import json
import os
import sys
from pathlib import Path

name = Path(sys.argv[0]).name
args = sys.argv[1:]
state = Path({state!r})
with (state / "calls.jsonl").open("a", encoding="utf-8") as log:
    log.write(json.dumps([name, *args]) + "\\n")
config = json.loads((state / "config.json").read_text(encoding="utf-8"))


def docker() -> int:
    store = state / "containers.json"
    containers = json.loads(store.read_text(encoding="utf-8")) if store.exists() else []
    words = args[1:] if args[:1] == ["container"] else args
    verb, rest = (words[0], words[1:]) if words else ("", [])
    named = [word for word in rest if word in containers]
    if verb == "run":
        wanted = rest[rest.index("--name") + 1]
        if wanted in containers:
            print(f"Conflict. The name {{wanted}} is already in use.", file=sys.stderr)
            return 125
        containers.append(wanted)
        print("0123456789ab")
    elif verb == "inspect":
        return 0 if named else 1
    elif verb in ("ps", "ls"):
        filters = [word.split("name=", 1)[1].strip("^/$") for word in rest if "name=" in word]
        for container in containers:
            if not filters or any(part in container for part in filters):
                quiet = any(w.startswith("-") and not w.startswith("--") and "q" in w for w in rest)
                print("0123456789ab" if quiet or "--quiet" in rest else container)
    elif verb in ("stop", "rm"):
        if not named:
            print("No such container", file=sys.stderr)
            return 1
        if verb == "rm":
            containers = [item for item in containers if item not in named]
    store.write_text(json.dumps(containers), encoding="utf-8")
    return 0


def git() -> int:
    words = args[2:] if args[:1] == ["-C"] else args
    verb = words[0] if words else ""
    if verb == "status" and config["dirty"]:
        print(" M README.md")
    elif verb == "rev-parse":
        print({sha!r})
    elif verb in ("diff", "diff-index"):
        return 1 if config["dirty"] else 0
    return 0


if name == "docker":
    sys.exit(docker())
if name == "git":
    sys.exit(git())
if name == "timedatectl":
    print({timezone!r})
    sys.exit(0)
if name == "sudo":
    command = [word for word in args if word != "-n"]
    os.execvp(command[0], command)
if name == "chown":
    sys.exit(0)
print(f"{{name}} must not be run by a test", file=sys.stderr)
sys.exit(97)
"""


class FakeHost:
    """Stub commands under ``root``; ``env()`` puts them first on ``PATH``."""

    def __init__(self, root: Path, *, dirty: bool = False, real_git: bool = False) -> None:
        """``real_git`` leaves ``git`` unstubbed, for a run against a throwaway repository."""
        self.bin = root / "bin"
        self.state = root / "state"
        self.bin.mkdir(parents=True)
        self.state.mkdir()
        (self.state / "config.json").write_text(json.dumps({"dirty": dirty}), encoding="utf-8")
        stub = _STUB.format(
            python=sys.executable, state=str(self.state), sha=SHORT_SHA, timezone=HOST_TIMEZONE
        )
        for command in _COMMANDS:
            if real_git and command == "git":
                continue
            path = self.bin / command
            path.write_text(stub, encoding="utf-8")
            path.chmod(0o755)

    def env(self, **extra: str) -> dict[str, str]:
        """The process environment for a script run against this host."""
        path = f"{self.bin}{os.pathsep}{os.environ['PATH']}"
        return {**os.environ, "PATH": path, **extra}

    def env_without_docker(self, **extra: str) -> dict[str, str]:
        """An environment whose ``PATH`` has the basic tools and no ``docker``."""
        tools = self.state / "tools"
        tools.mkdir()
        for tool in _BASIC_TOOLS:
            found = shutil.which(tool)
            if found:
                (tools / tool).symlink_to(found)
        return {**os.environ, "PATH": str(tools), **extra}

    def calls(self, command: str) -> list[list[str]]:
        """The argument lists ``command`` was run with, in order."""
        log = self.state / "calls.jsonl"
        if not log.exists():
            return []
        entries = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return [entry[1:] for entry in entries if entry[0] == command]
