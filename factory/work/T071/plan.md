# Task Plan — T071: Say how to deploy in the README

Task: T071
Run: RUN-2026-12-09-T071-PLAN
Date: 2026-12-09

## Goal

`README.md` gains a `## Deploying` section, right after `## Running with Docker Compose`, that tells
a reader how to run Mealie Manager from the published GHCR image, with the Docker host script, and
in a Proxmox VE LXC with the Proxmox script. The text matches the two scripts as they are in the
checkout, and no existing section changes.

## Acceptance Criteria

PRD acceptance test turned on: AT-063 (`tests/acceptance/test_f62_readme_deploying.py`, three tests).

1. AT-063 is enabled: the three `@pytest.mark.skip(reason="pending: F62 README deploying")` lines
   are deleted and nothing else in the file changes. All three tests pass.
2. `## Deploying` is directly after the `## Running with Docker Compose` section (that section
   includes its `### Bind mounts` subsection, so Deploying goes after Bind mounts and before
   `## Allow-listed sites`). Its text contains `deploy/docker/deploy.sh`,
   `deploy/proxmox/create-lxc.sh` and `ghcr.io/robearlam/mealie-manager`.
3. `## Deploying` has exactly the subsections `### Published image`, `### Docker host` and
   `### Proxmox VE LXC`, in that order. Every existing section's text is unchanged
   (`git diff README.md` shows additions only).
4. Published image: lists the tags `latest` (the `main` branch), `sha-<commit>` (short commit),
   `X.Y.Z` and `X.Y` (release tags). States that while the package is private, pulling needs
   `docker login ghcr.io` with a token that has `read:packages`.
5. Docker host: usage line, a first-run example and an upgrade example, and where the secret key
   lives. Says to upgrade with the same options as the first run. Says the default env file is
   `mealie-manager.env` in the current folder, so a run from another folder creates a new key and
   the stored API keys can no longer be read. The text includes `MEALIE_MANAGER_SECRET_KEY` and
   `mealie-manager.env`.
6. Proxmox VE LXC: usage, with create, static IP (`--ip` with `--gateway`) and update (`--update`)
   examples. Says it is run as root from a checkout on the Proxmox host and deploys the committed
   `HEAD`. Says how to back up: the CT, or `/etc/mealie-manager/env` with `/var/lib/mealie-manager`.
   Gives the two ADR-026 limits, one line each: `--update` does not upgrade uv inside the container,
   and a failed update can leave the service stopped until the update is run again.
7. Every option, default and command shown exists in `deploy/docker/deploy.sh` or
   `deploy/proxmox/create-lxc.sh` as they are now.
8. No line inside a code block starts with `## ` or `### `.
9. `factory/validate all` passes.

## Design

No UI, route, data or CLI change. The one artefact is README prose. Facts the text must take from the
scripts (verified against the checkout):

**Published image**
- Image `ghcr.io/robearlam/mealie-manager`. Tags from ADR-026: `latest` (default branch only),
  `sha-<short commit>`, `X.Y.Z`, `X.Y` (from a `vX.Y.Z` tag). A version tag never moves `latest`.
- Pull example: `docker login ghcr.io -u <github-user>`, with the token pasted at the prompt
  (not as an argument), then `docker pull ghcr.io/robearlam/mealie-manager:latest`.

**Docker host (`deploy/docker/deploy.sh`)**
- Usage: `deploy/docker/deploy.sh [--image IMAGE] [--build] [--name NAME] [--port PORT]
  [--volume VOLUME] [--env-file FILE] [--tz TZ] [--dry-run] [--help]`.
- Defaults: image `ghcr.io/robearlam/mealie-manager:latest`, name `mealie-manager`, port `8000`
  (host port to the container's 8000), volume `mealie-manager-data` (a named volume, or an absolute
  host path which the script chowns to 10001:10001 using `sudo` when not root), env file
  `./mealie-manager.env`, TZ from `/etc/timezone` else `UTC`.
- `--build` builds the checkout and tags `mealie-manager:local` instead of pulling.
- The env file is created (mode 0600) only if missing, with a new `MEALIE_MANAGER_SECRET_KEY` and
  `TZ`. An existing file is never changed. The key is never printed.
- Running it again pulls, stops and removes the container and starts a new one with the same data
  volume: that is the upgrade. `--dry-run` prints the commands.
- Needs `docker`, and `curl` for the health check (polls `/healthz` for up to 60 s,
  `MM_DEPLOY_HEALTH_TIMEOUT` seconds; do not document the variable, it is a test hook).
- Examples (first run, then upgrade with identical options):
  `deploy/docker/deploy.sh --port 8080 --volume /srv/mealie-manager` run twice; plus a default
  `deploy/docker/deploy.sh` run. Pick one pair so "same options" is concrete.

**Proxmox VE LXC (`deploy/proxmox/create-lxc.sh`)**
- Usage: two forms, create and `--update ID [--dry-run]`.
- Create options and defaults: `--ctid` (next free), `--hostname mealie-manager`,
  `--storage local-lvm`, `--template-storage local`, `--bridge vmbr0`, `--ip dhcp`, `--gateway`
  (required with a static `--ip`, which needs a prefix such as `192.168.1.50/24`), `--cores 2`,
  `--memory 1024`, `--disk 4`, `--port 8000`, `--tz` (host's, else UTC).
- Creates an unprivileged Debian 12 CT, installs the app natively (no Docker) under
  `/opt/mealie-manager`, env file `/etc/mealie-manager/env` (holds the key), data
  `/var/lib/mealie-manager`, systemd unit `mealie-manager`.
- `--update ID` replaces the code and restarts; the key and data stay; it cannot be combined with
  create options (only `--dry-run`).
- Run as root on the host from a checkout; deploys committed `HEAD` (uncommitted changes are not
  included, and the script says so).
- Examples: `deploy/proxmox/create-lxc.sh`; static IP:
  `deploy/proxmox/create-lxc.sh --ip 192.168.1.50/24 --gateway 192.168.1.1`;
  update: `deploy/proxmox/create-lxc.sh --update 105`.

## Approach

Edit `README.md` with the editor tools: one insertion between the end of `### Bind mounts` (the line
`  mealie-manager` / closing fence) and `## Allow-listed sites`. Use plain prose and fenced code
blocks in the README's existing voice (short paragraphs, `text` blocks with no language tag, as the
other blocks). Do not touch any other line. Then delete the three skip markers in
`tests/acceptance/test_f62_readme_deploying.py`; the acceptance file uses `import pytest` only for
those markers, and the delivering task must remove only the markers, so check `pytest` is still used
(it is not: ruff F401 would flag an unused import). If so, remove the now-unused `import pytest`
line too, since lint must pass; that is the minimal edit forced by the markers' removal.

Wording must not use a line start of `## ` or `### ` inside code. Do not repeat the secret key in an
example; show `MEALIE_MANAGER_SECRET_KEY=<64 hex characters>` only in prose if at all.

Also check `factory/backlog/acceptance.toml` (`enabled = false` for AT-063): follow what T069 and
T070 did for their AT entries (the factory flips it at finish; Build does not edit it unless those
tasks' diffs show the delivering task did).

## Slices

1. Draft `### Published image`: tags, login, pull.
2. Draft `### Docker host`: usage, first run, upgrade (same options), key location and the
   wrong-folder warning, `--build`, `--dry-run`.
3. Draft `### Proxmox VE LXC`: usage, create, static IP, update, root/checkout/`HEAD`, backup, the
   two limits.
4. Insert the section after `### Bind mounts`; confirm by diff that only additions exist.
5. Remove the skip markers (and the unused `import pytest` if lint demands it).
6. Compare every option and default in the text with both scripts, line by line.
7. Run `factory/validate all`.

## Test Plan

- Criteria 1-3, 8 (headings, order, names, subsection list, existing sections kept): the three
  AT-063 tests in `tests/acceptance/test_f62_readme_deploying.py`. They check the required strings
  `latest`, `sha-`, `docker login ghcr.io`, `read:packages`, `mealie-manager.env`,
  `MEALIE_MANAGER_SECRET_KEY`, `--gateway`, `--update`, `/etc/mealie-manager/env`,
  `/var/lib/mealie-manager`.
- Criteria 4-7 (content matching the scripts) are not fully machine-checked. Build checks them by
  hand against the scripts, and may run `bash deploy/docker/deploy.sh --help` and
  `bash deploy/proxmox/create-lxc.sh --help` (both read-only) to compare option lists. QA repeats
  this and runs both with `--dry-run` for the exact examples shown (the Docker script needs
  `docker` on PATH even in a dry run; the Proxmox dry run needs none).
- Criterion 3 "existing sections unchanged": `git diff README.md` has no removed or edited lines.
- Criterion 9: `factory/validate all`.
- No new tests are added; AT-063 already covers the PRD examples.

## Risks

- The README can drift from the scripts: mitigated by the line-by-line comparison and QA's dry
  runs.
- The `docker pull`/login text is true only while the package is private (the task says so); wording
  must say "while the package is private" so it stays correct if it is made public.
- A line in a code block starting with `## ` or `### ` would break AT-063's split; avoid comment
  lines starting `#` followed by `#`. Single `# comment` lines in a code block are fine for the test
  (it needs `^## `), but avoid them anyway.
- Removing the markers may leave `import pytest` unused and fail ruff; handled in slice 5.
- Examples with real-looking addresses: use private-range placeholders (192.168.1.x) only.

## Decisions

- The Deploying section goes after `### Bind mounts`, not between Compose's prose and Bind mounts —
  Bind mounts is a subsection of Running with Docker Compose, and AT-063 needs Deploying to be the
  next `##` after it.
- `MM_DEPLOY_HEALTH_TIMEOUT` is not documented — ADR-026 says it is a test hook of the Docker
  script, and the task asks only for the scripts' options.
- Docker example uses `--port 8080 --volume /srv/mealie-manager` in both first-run and upgrade —
  makes "same options" concrete and shows the host-path chown behaviour; the default run is shown
  too.
- If removing the AT-063 skip markers leaves `import pytest` unused, remove that import — lint is
  part of `factory/validate all` and this is the smallest change the removal forces.
- Do not edit `factory/backlog/acceptance.toml` unless T069/T070 precedent shows Build does —
  that file belongs to factory state.
