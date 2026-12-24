# ADR-026: Deployment: published image, Docker host script and Proxmox LXC install

Date: 2026-12-09

## Status

Accepted (RUN-2026-12-09-PROJECT-ARCHREV). Amends ADR-001 (shipping, dev dependencies) and
ADR-003 (how deployment files are tested). Amended by ADR-027: the "Image workflow" section
(`image.yml`) is superseded by a manual `release.yml`, and both scripts pass a version.
Superseded by ADR-028 for the Proxmox parts only (`create-lxc.sh`, its testing rule, and the
unchanged `ci.yml` and port 8000 statements); the image and Docker script rules stand.

## Context

ADR-001 ships one thing: a `Dockerfile` that someone builds by hand. PRD 011 adds a published
image, a script for any Docker host and a script that installs the app natively in a Proxmox LXC.
The PRD fixes the options, steps and messages. It leaves open where the files live, how they stay
in step with the `Dockerfile`, how they are tested without Docker or Proxmox, and several shell
details that decide whether the PRD's examples pass on both macOS and Linux.

## Decision

**Files.** `.github/workflows/image.yml`, `deploy/docker/deploy.sh` and
`deploy/proxmox/create-lxc.sh`. The app, `Dockerfile`, `docker-compose.yml` and `ci.yml` do not
change. The image stays the main way to ship; the LXC install is a second one, without Docker.

**The `Dockerfile` is the one source for the runtime.** The LXC script reads the uv version from
its `COPY --from=ghcr.io/astral-sh/uv:X.Y.Z` line, with no copy of the number in the script. The
unit's `ExecStart` has the same arguments as `CMD`; only the install root (`/opt/mealie-manager`)
and the port differ. A test compares them.

**Image workflow.** `docker/metadata-action@v5` with:

- `images: ghcr.io/robearlam/mealie-manager`
- `flavor: latest=false`, so a version tag never moves `latest`
- `tags:` `type=raw,value=latest,enable={{is_default_branch}}`,
  `type=sha,prefix=sha-,format=short`, `type=semver,pattern={{version}}`,
  `type=semver,pattern={{major}}.{{minor}}`

The three OCI labels are the action's own (`labels: ${{ steps.<id>.outputs.labels }}`); its version
label is `latest` on `main` and `X.Y.Z` on a tag. The action versions are the PRD's, plus
`actions/checkout@v4`. The file is written with the editor tools. If the factory guard refuses a
write under `.github/`, the task parks for the human. Nobody writes the file elsewhere and moves it
in, or gets round the guard any other way.

**Both scripts.**

- `#!/usr/bin/env bash`, `set -euo pipefail`, committed executable (git mode `100755`).
- They run under macOS's bash 3.2 and BSD tools as well as on Linux: no `mapfile`, associative
  arrays or `${var,,}`, and no bare expansion of a possibly empty array.
- The repo root comes from the script's own location (`pwd -P`), not the working directory.
- The secret key is `od -An -N32 -tx1 /dev/urandom` with spaces and newlines removed (64 hex
  characters). No `tr </dev/urandom | head`, which fails under `pipefail`.
- The key is never printed and never passed as a command argument. A file that holds it is
  created under `umask 077`.
- A `+ ` line is the command's words joined with single spaces (no `printf %q`), as the PRD's
  examples show.
- Usage errors (unknown option, missing value, missing gateway) are reported before any check of
  the machine, and exit 2.

**Docker script.** A dry run still does the `docker` PATH check. It creates nothing, and prints
`docker stop` and `docker rm` without asking whether the container exists.
`MM_DEPLOY_HEALTH_TIMEOUT` (seconds, default 60) is read by this script only; `0` skips the poll
and reports success.

**Proxmox script.**

- `run` carries every command that acts on the host or the container (`pct`, `pveam`, `pvesh`,
  `git archive`). Read-only local lookups (`git status`, `git rev-parse`, the `Dockerfile`, the
  time zone) are plain, also run in a dry run, and never make it fail. So the script works from a
  folder that is not a git checkout.
- A dry run creates no file, temporary ones included.
- The unit and env file are template text in the script. Each is rendered to a host temporary file,
  sent with `pct push`, given its owner and mode with `pct exec`, and the temporary file is
  removed. A dry run prints both texts verbatim, one line each, unindented and without `+ `, with
  `MEALIE_MANAGER_SECRET_KEY=<generated>`. There is no `--print-unit` option.
- uv comes from its versioned installer, `https://astral.sh/uv/X.Y.Z/install.sh`, into
  `/usr/local/bin`. It is run as `/usr/local/bin/uv sync --locked --no-dev --directory
  /opt/mealie-manager` with `UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python` and, as in the
  `Dockerfile`, `UV_COMPILE_BYTECODE=1` (the service cannot write bytecode under
  `ProtectSystem=strict`).
- The service user is created with `useradd --system --user-group`, so the group
  `mealie-manager` exists for the env file.
- The source is archived and pushed before the old tree is touched. `--update` then removes
  everything in `/opt/mealie-manager` except `python/` and extracts. It writes neither the env
  file, the data folder nor the unit, and reads the health check's port from the installed unit.

**Secrets in the checkout.** `.gitignore` gains `mealie-manager.env`, the Docker script's default
env file.

**Testing.**

- Dev dependency `shellcheck-py` (`uv add --dev shellcheck-py`).
- The PRD's examples are acceptance tests, `tests/acceptance/test_f59_<slug>.py` onward. They run
  the scripts as subprocesses (`bash <script>`) and read files; they use no HTTP route.
- No test reaches Docker, Proxmox, GHCR or the network. The Docker script's tests put a fake
  `docker` first on `PATH` and set `MM_DEPLOY_HEALTH_TIMEOUT=0`. The Proxmox script is only run
  with `--help`, an unknown option or `--dry-run`.
- A `shellcheck` test skips, with the reason, only when the binary cannot start. A finding, or a
  missing dependency, fails.
- `image.yml` is parsed with PyYAML, already locked through `uvicorn[standard]` (the `on` key
  loads as `True`; the import needs a typed `# type: ignore` for the missing stubs).

## Consequences

- `factory/validate test` now lints the shell scripts; no validate command or stack entry changes.
- Real Docker, Proxmox and publish runs are by hand. Dry runs prove the commands, not that `pct`,
  the unit's hardening in an unprivileged LXC or the uv download work.
- `image.yml` does not wait for `ci.yml`, so an image can be published from a failing commit.
- `--update` does not reinstall uv. After a uv bump in the `Dockerfile`, an existing container keeps
  its old uv, as the PRD's update steps say.
- A failed update can leave the service unable to start until the update is run again.
- Pushing a workflow file needs a Git credential allowed to change workflows.

## Alternatives Considered

- **Docker inside the LXC:** the PRD rules it out; it needs extra container features and is
  fragile.
- **Cloning the repo inside the container:** the repo is private, so the container would need a
  credential.
- **Publishing from a job in `ci.yml`:** would gate on the checks, but the PRD wants a separate
  workflow and an unchanged `ci.yml`.
- **A system `shellcheck` package or a separate validate check:** needs a tool outside `uv` on
  every machine; ADR-001 keeps `uv` as the only one.
- **`types-PyYAML` or matching the workflow as text:** a second new dependency, or a test that does
  not parse the file as the PRD asks.
