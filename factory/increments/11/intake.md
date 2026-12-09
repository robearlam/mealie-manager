# Change Intake — Increment 11

PRD: factory/prds/011-mealie-manager-deploy.md
Date: 2026-12-09

## Summary <!-- required -->

The PRD automates deployment without changing the app. A new GitHub Actions workflow publishes the existing image to `ghcr.io/robearlam/mealie-manager` for amd64 and arm64. `deploy/docker/deploy.sh` creates or upgrades a container on any Docker host. `deploy/proxmox/create-lxc.sh`, run on a Proxmox VE 8 host, creates an unprivileged Debian 12 LXC with a native systemd install, and updates it later. The README gains a `## Deploying` section. One dev dependency, `shellcheck-py`, is added. There are two milestones: the published image with the Docker script (Features 1 and 2), then Proxmox with the README (Features 3 and 4).

## Behaviour Changes <!-- required -->

None

The PRD's "Changes to Existing Features" section says "None. The app, its UI, `Dockerfile`, `docker-compose.yml` and `.github/workflows/ci.yml` keep working exactly as today, and every existing acceptance test and the unit tests in `tests/unit/test_packaging.py` keep passing unchanged." No acceptance test may be superseded in this increment.

## New Behaviour <!-- required -->

1. **Image publishing** (`.github/workflows/image.yml`, separate from `ci.yml`).
   - Runs on a push to `main` (tags `latest` and `sha-<7>`) and on a pushed tag `vX.Y.Z` (tags `X.Y.Z`, `X.Y` and `sha-<7>`, without moving `latest`). It does not run on pull requests.
   - Builds `linux/amd64` and `linux/arm64`, sets the OCI source, revision and version labels, logs in with `GITHUB_TOKEN`, and has `contents: read, packages: write`.
   - Needed: the five Docker actions listed under Stack Changes, and a test that parses the workflow. "The image appears at `:latest`" is checked by hand after the merge.
2. **`deploy/docker/deploy.sh`** with the PRD's options, six steps, messages and exit codes. It creates the env file once (mode `0600`, 64-character key, `TZ`) and never changes or prints it.
   - Needed: tests for `bash -n`, `shellcheck`, `--help`, an unknown option, two dry runs, and real runs against a fake `docker` with `MM_DEPLOY_HEALTH_TIMEOUT=0`.
3. **`deploy/proxmox/create-lxc.sh`** with create and `--update` flows, one `run` helper for host commands, a hardened systemd unit and an env file from template text, and the uv version read from the `Dockerfile`.
   - Needed: tests for `bash -n`, `shellcheck`, `--help`, an unknown option, the static-IP create and missing-gateway dry runs, the update dry run, the unit and env-file contents, and the uv version.
4. **README `## Deploying`** after `## Running with Docker Compose`, with subsections for the published image, a Docker host and a Proxmox VE LXC (including backup). Needed: a test of the heading's position and the three names.

New dev dependency: `shellcheck-py` (`uv add --dev`). No new runtime dependency, app environment variable, schema change or `factory/stack.toml` entry. `MM_DEPLOY_HEALTH_TIMEOUT` is read by the Docker script only.

## Contract Impact <!-- required -->

The change alters no function, class, route or message of the app. The one existing file an earlier acceptance test reads that this change edits is `pyproject.toml` (the new dev dependency).

- `tests/acceptance/test_f58_env_ignore.py` — `pyproject.toml`: design keeps it working

## Conflicts <!-- required -->

None of these changes existing behaviour.

- **Who may write `.github/`.** The PRD requires a new `.github/workflows/image.yml`. The project's history says agents are guarded from `.github/` (T010 notes, the T022 task, the T015 CI failure note), and the CI edits then were made by a human. The factory guard also refused Bash commands naming `.github/` during this intake. Reading chosen: the guard stands and nothing works around it. See Risks.
- **Testing standard.** The PRD calls the script, workflow and README checks "unit tests". The standard limits `tests/unit/` to pure code, under 50 ms each, and the script tests start processes. Reading chosen: keep the standard's limit for existing tests, and register the PRD's examples as acceptance tests (`tests/acceptance/test_f59_...` onward), as increments 9 and 10 did with static and subprocess checks.
- **"One Docker container".** `AGENTS.md` and ADR-001 describe shipping as a Docker image. The Proxmox install runs without Docker. Reading chosen: it is an extra way to install, and the image, Compose file and `ci.yml` stay as they are.
- **Compose volume name.** The PRD speaks of "Compose's `manager-data` volume". Docker names a Compose volume with the project prefix (for example `mealie-manager_manager-data`), while the README's "Image only" command uses an unprefixed `manager-data`. Reading chosen: neither changes. The scripts use only the volume they are given, and the new README text should say how to find the real name.
- **ExecStart and `CMD`.** The PRD says ExecStart is the same command as the `Dockerfile`'s `CMD`, "apart from the port", but its own path is `/opt/mealie-manager/.venv/bin/uvicorn`, not `/app/.venv/bin/uvicorn`. Reading chosen: the arguments match apart from the port value, and the install root differs. The `Dockerfile` is not changed.
- **Step numbering.** Create step 6 says "(step 7 of Update repeats this)", but Update has no step 7. Reading chosen: Update repeats create step 6.

## Assumptions <!-- required -->

- `--update` takes no `--port`, so the update's health check reads the port from the installed unit. Update leaves the unit and the env file as they are.
- A dry run of `--update` also skips the container and install checks, because they need `pct`. Dry runs never print a real key, and show the env file with a placeholder.
- The unit and env-file text is checked through the dry-run output. No `--print-unit` option is added, so `--help` matches the PRD's usage.
- The Docker script's dry run keeps the PRD's step order, and its tests put the fake `docker` on the PATH, so they need no real Docker.
- `MM_DEPLOY_HEALTH_TIMEOUT=0` skips polling, prints the success line and exits 0.
- For a host-path `--volume`, the folder is created if missing and `chown 10001:10001` is applied to the folder itself, not recursively. The tests do not call real `sudo`.
- `<host>` in the success message is the machine's host name. The health poll uses `curl` on the host.
- The version label on a `vX.Y.Z` tag is `X.Y.Z`, matching the image tag.
- "POSIX-bash" means bash that also runs on macOS's bash 3.2 and BSD tools, since tests run on a Mac and on Linux CI.
- The Proxmox host has `git`, which "a checkout of this repo on it" implies.
- `mealie-manager.env` is added to `.gitignore`, because the default `--env-file` puts a secret in the checkout when the script is run from it. The PRD does not list `.gitignore` as unchanged.
- The workflow test reads YAML with PyYAML, already locked through `uvicorn[standard]`, or matches text as `test_packaging.py` does. No second new dev dependency is added. PyYAML reads the `on:` key as boolean `True`, and mypy needs an ignore for its missing stubs.
- Every action in `image.yml` is pinned to a major version, including checkout (`actions/checkout@v4`, as in `ci.yml`).
- The project has no `factory/packs/` directory, so there are no pack needs or gaps.

## Risks <!-- required -->

- **`image.yml` may not be writable by the factory.** If the guard refuses Write under `.github/`, Feature 1 needs a human to add the file, and its test cannot pass until then. This is the likeliest stall in this increment. Planning should keep the workflow and its test in their own task, so Features 2 to 4 are not held up.
- **`latest` moving on a version tag.** `docker/metadata-action` adds `latest` for semver tags by default. The workflow needs that turned off (`flavor: latest=false`) and `latest` enabled only on the default branch.
- **A new key from a different folder.** The default `--env-file` is relative to the working directory. An upgrade run from elsewhere creates a new key, and the stored API keys can no longer be read. The same happens when an existing volume (such as Compose's) is passed with a new env file. The README should say to keep and pass the same file.
- **Generating the key.** A `tr </dev/urandom | head` pipeline fails under `set -o pipefail`, and behaves differently on macOS without `LC_ALL=C`.
- **Publishing is not gated.** `image.yml` runs beside `ci.yml` on `main`, so an image can be published from a commit whose checks fail. The arm64 build under QEMU is slow, and runs on every merge.
- **Private package.** The first `deploy.sh` run on another host fails at `docker pull` without `docker login ghcr.io`.
- **Port clash with Compose.** On a host already running the Compose stack, port 8000 is taken, and `docker run` fails after any same-named container has been removed.
- **Failed update or create.** Update replaces `/opt/mealie-manager` before `uv sync` succeeds, so a network failure leaves the service unable to start until the update is run again. A create that fails part-way leaves a container that a rerun with the same ID refuses.
- **Not proven on real hosts.** Docker and Proxmox runs, and the publish itself, are by hand. Dry runs and stubs cannot show that `pct`, the systemd hardening in an unprivileged LXC, or the uv download work.
- **`shellcheck-py` wheel.** If there is no wheel for a platform, the source build downloads from a host outside the sandbox list. The PRD allows a skip only when the binary cannot start, so an install failure is a real failure.
