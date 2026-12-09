# Change PRD — Mealie Manager: published Docker image and a Proxmox LXC installer

## Goal

Today Mealie Manager runs only where someone checks out the repo and builds the image by hand (`docker build` or `docker compose up --build`). This change automates deployment in three ways. CI publishes a ready-made image to the GitHub Container Registry. One script creates or upgrades a Mealie Manager container on any Docker host. One script, run on a Proxmox VE host, creates an LXC container with Mealie Manager installed and running as a service, and upgrades it later. The app itself doesn't change.

## Changes to Existing Features

None. The app, its UI, `Dockerfile`, `docker-compose.yml` and `.github/workflows/ci.yml` keep working exactly as today, and every existing acceptance test and the unit tests in `tests/unit/test_packaging.py` keep passing unchanged. The README gains new sections (Feature 4), and its existing sections stay as they are.

## New Features

### 1. CI publishes the image to GHCR

A new workflow, `.github/workflows/image.yml`, separate from `ci.yml`, builds the existing `Dockerfile` and pushes it to `ghcr.io/robearlam/mealie-manager`:

- **On a push to `main`:** tags `latest` and `sha-<7-char commit>`.
- **On a pushed tag `vX.Y.Z`:** tags `X.Y.Z`, `X.Y` and `sha-<7-char commit>`. A tag doesn't move `latest`.
- **Platforms:** `linux/amd64` and `linux/arm64`, with Docker Buildx and QEMU.
- **Labels:** OCI labels `org.opencontainers.image.source` (the repo URL), `org.opencontainers.image.revision` (the commit) and `org.opencontainers.image.version` (the tag, or `latest`).
- **Credentials:** it logs in with the built-in `GITHUB_TOKEN`, and the workflow has `permissions: contents: read, packages: write`. No other secret is needed.
- **Pull requests:** it doesn't run. The existing `docker` job in `ci.yml` already builds and smoke-tests the image on every PR.

The tags and labels come from `docker/metadata-action`. Every third-party action is pinned to a major version, as `ci.yml` does today.

How you'd know it works:
- A unit test parses `image.yml` and checks:
  - its triggers are `push` to `main` and tags matching `v*`, with no `pull_request`
  - `packages: write` is set
  - the image name is `ghcr.io/robearlam/mealie-manager`
  - the platforms are exactly `linux/amd64,linux/arm64`
  - the tag rules give `latest` only on the default branch, `sha-` short tags, and semver `{{version}}` and `{{major}}.{{minor}}` on tags
- After the merge, the image appears at `ghcr.io/robearlam/mealie-manager:latest`.

### 2. `deploy/docker/deploy.sh` creates or upgrades a container on a Docker host

A POSIX-bash script that sets up Mealie Manager on any machine with Docker. It's safe to run again: a second run upgrades.

```
deploy/docker/deploy.sh [--image IMAGE] [--build] [--name NAME] [--port PORT]
                        [--volume VOLUME] [--env-file FILE] [--tz TZ] [--dry-run] [--help]
```

| Option | Default | Meaning |
|---|---|---|
| `--image` | `ghcr.io/robearlam/mealie-manager:latest` | Image to pull and run |
| `--build` | off | Build the image from this checkout with `docker build` instead of pulling it, and tag it `mealie-manager:local` |
| `--name` | `mealie-manager` | Container name |
| `--port` | `8000` | Host port mapped to the container's 8000 |
| `--volume` | `mealie-manager-data` | Named volume, or an absolute host path, mounted at `/data` |
| `--env-file` | `./mealie-manager.env` | File that holds `MEALIE_MANAGER_SECRET_KEY` and `TZ` |
| `--tz` | the host's time zone (`/etc/timezone`, else `UTC`) | Written to the env file only when the script creates it |
| `--dry-run` | off | Print every command it would run, each on its own line starting `+ `, and run none |

What it does, in order:
1. It checks that `docker` is on the PATH, else it exits 1 with `Docker is not installed or not on the PATH.`
2. If the env file doesn't exist, it creates it with mode `0600`. The file holds a new 64-character random `MEALIE_MANAGER_SECRET_KEY` (from `/dev/urandom`) and `TZ`. If the env file exists, it's never changed, so the key survives every upgrade.
3. It pulls the image (`docker pull`), or builds it with `--build`.
4. If a container with that name exists, it stops and removes it. The data volume stays.
5. It runs `docker run -d --name NAME --restart unless-stopped -p PORT:8000 -v VOLUME:/data --env-file FILE IMAGE`.
6. It polls `http://127.0.0.1:PORT/healthz` every 2 seconds for up to 60 seconds. On success it prints `Mealie Manager is running at http://<host>:PORT` and exits 0. Otherwise it prints the last 50 lines of `docker logs` and exits 1.

If `--volume` is a host path, the script creates the folder when it's missing and runs `chown 10001:10001` on it (the image's `app` user), using `sudo` when it isn't root. It never prints the secret key.

How you'd know it works:
- `bash -n` passes, and `shellcheck` reports nothing.
- `--help` prints the usage above and exits 0. An unknown option prints the usage to stderr and exits 2.
- With `--dry-run --env-file <tmp>/x.env` and no env file there, the output contains:
  - `+ docker pull ghcr.io/robearlam/mealie-manager:latest`
  - `+ docker run -d --name mealie-manager --restart unless-stopped -p 8000:8000 -v mealie-manager-data:/data --env-file <tmp>/x.env ghcr.io/robearlam/mealie-manager:latest`
  - nothing is created at `<tmp>/x.env`
- `--dry-run --build --port 9000` prints `+ docker build -t mealie-manager:local <repo root>` and a `docker run` with `-p 9000:8000 … mealie-manager:local`.
- A test with a fake `docker` on the PATH (a stub script that logs its arguments and serves no health check) runs the script for real. It shows that:
  - the env file is created with mode `0600`, a `MEALIE_MANAGER_SECRET_KEY` of 64 characters, and the given `TZ`
  - a second run leaves the file byte-for-byte the same
  - the key appears nowhere in the script's output
  - the health check is skipped by a `MM_DEPLOY_HEALTH_TIMEOUT=0` override that exists for tests

  Every test sets that override, so none waits.

### 3. `deploy/proxmox/create-lxc.sh` creates or upgrades an LXC on Proxmox VE

A bash script run as root on a Proxmox VE 8 host, from a checkout of this repo. It creates an unprivileged Debian 12 LXC and installs Mealie Manager in it natively (uv, a virtualenv and systemd, without Docker in the container), then starts it. The repo is private, so the container never clones it: the script pushes this checkout's committed source into the container (`git archive HEAD` → `pct push`). (assumed: native install, not Docker-in-LXC, because Docker in an unprivileged LXC needs extra features and is fragile.)

```
deploy/proxmox/create-lxc.sh [--ctid ID] [--hostname NAME] [--storage STORAGE]
    [--template-storage STORAGE] [--bridge BRIDGE] [--ip dhcp|CIDR] [--gateway IP]
    [--cores N] [--memory MB] [--disk GB] [--port PORT] [--tz TZ] [--dry-run] [--help]
deploy/proxmox/create-lxc.sh --update ID [--dry-run]
```

| Option | Default |
|---|---|
| `--ctid` | next free ID from `pvesh get /cluster/nextid` |
| `--hostname` | `mealie-manager` |
| `--storage` (root disk) | `local-lvm` |
| `--template-storage` | `local` |
| `--bridge` | `vmbr0` |
| `--ip` | `dhcp` (with a CIDR such as `192.168.1.50/24`, `--gateway` is required, else exit 2 with `--gateway is required with a static --ip.`) |
| `--cores` / `--memory` / `--disk` | `2` / `1024` / `4` |
| `--port` | `8000` |
| `--tz` | the host's time zone (`timedatectl show -p Timezone --value`, else `UTC`) |

**Create**, in order:
1. It checks that it runs as root and that `pct` and `pveam` exist, else it exits 1 with `Run this on a Proxmox VE host as root.` If `--ctid` is given and taken (`pct status ID` succeeds), it exits 1 with `Container ID <ID> already exists.`
2. It runs `pveam update` and picks the newest `debian-12-standard_*_amd64.tar.zst` from `pveam available --section system`. If that template isn't on the template storage yet, it downloads it (`pveam download`).
3. It runs `pct create ID STORAGE_TEMPLATE --hostname … --cores … --memory … --swap 512 --rootfs STORAGE:DISK --net0 name=eth0,bridge=BRIDGE,ip=IP[,gw=GATEWAY] --unprivileged 1 --features nesting=1 --onboot 1 --timezone TZ`, then `pct start ID`.
4. It waits up to 60 seconds for the container to have network access. It checks by running `getent hosts deb.debian.org` inside the container.
5. Inside the container (`pct exec ID -- …`) it:
   - installs `ca-certificates curl tzdata` with apt
   - creates a system user `mealie-manager` with no login shell
   - installs uv (pinned to the same version as the `Dockerfile`'s `COPY --from=ghcr.io/astral-sh/uv:X.Y.Z`, read from the `Dockerfile`) into `/usr/local/bin`
6. It pushes the source and installs it (step 7 of Update repeats this):
   - `git archive --format=tar.gz HEAD` from the repo root, then `pct push` it to `/tmp`
   - extracts it into `/opt/mealie-manager`
   - runs `uv sync --locked --no-dev` there, with `UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python` so the service user can read the Python uv installs
   - `chown -R root:root /opt/mealie-manager` (the code isn't writable by the service)
7. It writes `/etc/mealie-manager/env` (owner `root:mealie-manager`, mode `0640`) with:
   - a new 64-character random `MEALIE_MANAGER_SECRET_KEY`
   - `MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager`
   - `TZ`

   It creates `/var/lib/mealie-manager`, owned by `mealie-manager`, mode `0750`.
8. It installs `/etc/systemd/system/mealie-manager.service` and runs `systemctl enable --now mealie-manager`. The unit has:
   - `User=mealie-manager`
   - `EnvironmentFile=/etc/mealie-manager/env`
   - `WorkingDirectory=/opt/mealie-manager`
   - `ExecStart=/opt/mealie-manager/.venv/bin/uvicorn --factory mealie_manager.main:create_app --host 0.0.0.0 --port PORT`
   - `Restart=on-failure`, `NoNewPrivileges=true`, `ProtectSystem=strict`, `ReadWritePaths=/var/lib/mealie-manager`, `PrivateTmp=true`

   The ExecStart is the same command as the `Dockerfile`'s `CMD`.
9. It polls `http://127.0.0.1:PORT/healthz` inside the container for up to 60 seconds. On success it prints `Mealie Manager is running at http://<container IP>:PORT (CT <ID>)` and exits 0. Otherwise it prints `journalctl -u mealie-manager -n 50` and exits 1.

**Update** (`--update ID`):
- It checks that container ID exists and has `/opt/mealie-manager`, else it exits 1 with `Container <ID> has no Mealie Manager install to update.`
- It repeats step 6 into a fresh `/opt/mealie-manager`, keeping only `python/` (the old tree is replaced, not merged).
- It runs `systemctl restart mealie-manager` and the health check from step 9.
- It never touches `/etc/mealie-manager/env` or `/var/lib/mealie-manager`. The secret key and the data survive.

Database migrations need nothing extra: the app already runs them at startup.

Every command run on the host goes through one `run` helper. With `--dry-run` that helper prints the command as `+ <command>` and runs nothing. A dry run skips the root, `pct` and `pveam` checks, uses `100` when no `--ctid` is given, and uses the template name `debian-12-standard_12.0-1_amd64.tar.zst` instead of querying `pveam`, so it works on any machine. The script never prints the secret key. A `.tar.gz` of uncommitted changes isn't made: it prints `Deploying commit <short sha>; uncommitted changes are not included.` when the tree is dirty.

How you'd know it works:
- `bash -n` passes, and `shellcheck` reports nothing.
- `--help` prints the usage above and exits 0. An unknown option exits 2 with the usage on stderr.
- `--dry-run --ctid 123 --ip 192.168.1.50/24 --gateway 192.168.1.1` prints a `+ pct create 123 local:vztmpl/debian-12-standard_12.0-1_amd64.tar.zst` line that includes `--hostname mealie-manager`, `--unprivileged 1`, `--features nesting=1`, `--onboot 1`, `--rootfs local-lvm:4` and `--net0 name=eth0,bridge=vmbr0,ip=192.168.1.50/24,gw=192.168.1.1`, then `+ pct start 123`, then a `pct push 123` of the source archive.
- `--dry-run --ip 192.168.1.50/24` (no gateway) exits 2 with `--gateway is required with a static --ip.`
- `--dry-run --update 123` prints a `pct push 123`, `uv sync --locked --no-dev` and `systemctl restart mealie-manager`, and no `pct create`, and nothing that writes `/etc/mealie-manager/env`.
- The systemd unit and env-file contents come from template text the script holds. A test extracts them, either from a `--print-unit` debug option or by checking the dry-run output. It checks the `User`, `EnvironmentFile`, `ExecStart` (matching the `Dockerfile`'s `CMD` apart from the port) and hardening lines above.
- A test checks that the uv version the script installs is read from the `Dockerfile`, so the two can't drift.
- Real Proxmox runs are by hand (Out of Scope). README Feature 4 says how.

### 4. README: deployment sections

`README.md` gains a `## Deploying` section with three subsections, placed after `## Running with Docker Compose`, and every existing section stays as it is:

- **Published image:** the tags from Feature 1. Pulling needs `docker login ghcr.io` with a GitHub personal access token that has `read:packages`, while the package is private.
- **Docker host:** Feature 2's usage, with the first-run and upgrade examples, and where the secret key lives.
- **Proxmox VE LXC:** Feature 3's usage, with create, static IP and update examples. Plus how to back up: back up the CT, or `/etc/mealie-manager/env` with `/var/lib/mealie-manager`.

How you'd know it works:
- A unit test checks that `README.md` has the `## Deploying` heading after `## Running with Docker Compose`, and mentions `deploy/docker/deploy.sh`, `deploy/proxmox/create-lxc.sh` and `ghcr.io/robearlam/mealie-manager`.

## Compatibility

No breaking changes. No data or migrations change. `Dockerfile`, `docker-compose.yml` and `ci.yml` are unchanged. An existing `docker compose` setup and its volumes keep working. The new scripts never touch Compose's `manager-data` volume unless the user passes it to `--volume`.

## Stack Changes

- **Dev dependency `shellcheck-py`**, added with `uv add --dev`. It's the `shellcheck` binary as a wheel from PyPI, so tests can lint the scripts with no system package. The tests that run `shellcheck` find it through `uv run`, and skip with a clear reason only if the binary can't start.
- **GitHub Actions used by `image.yml`:** `docker/setup-qemu-action@v3`, `docker/setup-buildx-action@v3`, `docker/login-action@v3`, `docker/metadata-action@v5`, `docker/build-push-action@v6`.

No change to `factory/stack.toml`: PyPI is already in its sandbox hosts.

## Delivery Milestones

1. **Published image:** Features 1 and 2.
2. **Proxmox LXC:** Feature 3, then Feature 4 (the README covers both).

## Out of Scope

- **Running the scripts against a real Docker host or Proxmox host in tests or CI.** Tests use `--dry-run` and stubs. The first real runs are by hand.
- **Making the GHCR package public, or publishing to Docker Hub.** The package's visibility is a setting the human changes on GitHub.
- **Docker inside the LXC, and LXC templates other than Debian 12.**
- **Running Mealie itself in the LXC.** The script installs Mealie Manager only. Mealie keeps running wherever it runs today.
- **A release process that creates `vX.Y.Z` tags.** Feature 1 only reacts to tags pushed by hand.
- **Changes to the app, its UI, `Dockerfile`, `docker-compose.yml` or `ci.yml`.**

## Environment

None for tests. Publishing needs no new secret (`GITHUB_TOKEN` with `packages: write`). The Proxmox script needs, on the human's side, a Proxmox VE 8 host with internet access and a checkout of this repo on it.
