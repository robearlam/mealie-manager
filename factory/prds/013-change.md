# Change PRD — Mealie Manager: one-command Proxmox installer

## Goal

Let anyone with a Proxmox VE server install Mealie Manager by pasting one command into the Proxmox shell. The script creates an LXC container, installs Mealie Manager in it, and finishes by printing the URL where the app can be reached. The experience follows the Proxmox community scripts (`https://github.com/community-scripts/ProxmoxVE`): the same opening questions, the same look and the same shared base scripts, so the installer can later be submitted to that repository as a pull request with little rework. It works the same way as the installer built for the maintainer's Spend Tracker app.

The installer downloads from `robearlam/mealie-manager`, so that repository has to be public for it to work. The maintainer makes it public by hand once this change is built.

## Changes to Existing Features

### 1. The checkout-based Proxmox script is replaced (AT-062, AT-068)

**Today:** `deploy/proxmox/create-lxc.sh`, run as root from a checkout of this repository on the Proxmox host, creates a Debian 12 container and installs the checked-out commit. `--update ID`, run on the host, upgrades it.

**New:** `deploy/proxmox/create-lxc.sh` is deleted. The new installer (New Features, 1 to 3) is the only Proxmox install. The old script was never used, so no containers made with it exist and there is nothing to upgrade.

Example: `deploy/proxmox/` no longer exists, and the README's Proxmox instructions start with the one-line install command.

**Acceptance tests affected:** AT-062 (`tests/acceptance/test_f61_proxmox_lxc.py`) and AT-068 (`tests/acceptance/test_f67_proxmox_version.py`) are superseded by this PRD's tests for New Features 1 to 3.

**Other tests affected:** `tests/integration/test_proxmox_usage.py` is removed. Shared test helpers that also serve the Docker script or the version helper stay, without their `create-lxc.sh` parts. AT-065 and AT-066 keep passing unedited; AT-061 and AT-067 change only in the port (section 3).

### 2. README: the Proxmox and Published image sections (AT-063)

**Today:** under `## Deploying`, "Proxmox VE LXC" documents `create-lxc.sh`, and "Published image" says that pulling needs `docker login ghcr.io` with a `read:packages` token while the package is private.

**New:**
- "Proxmox VE LXC" keeps its heading and place, and its content is replaced (New Features, 4).
- The `docker login ghcr.io` and `read:packages` instructions are removed, because the maintainer makes the image package public too.
- The introduction to `## Deploying` says that only the Docker host script needs a checkout.
- Everything else in the README stays, apart from the port (section 3).

Example: a reader following "Published image" sees `docker pull ghcr.io/robearlam/mealie-manager:latest` with no login step.

**Acceptance tests affected:** in AT-063 (`tests/acceptance/test_f62_readme_deploying.py`):
- `test_f62_deploying_follows_docker_compose_and_names_the_three_ways` expects `ct/mealie-manager.sh` instead of `deploy/proxmox/create-lxc.sh`.
- `test_f62_deploying_has_the_three_subsections` keeps the same three headings. It no longer expects `docker login ghcr.io`, `read:packages`, `deploy/proxmox/create-lxc.sh`, `--gateway` or `--update`, and expects the texts in New Features, 4 instead.
- `test_f62_existing_sections_stay` is unchanged.

AT-069 (the Releases section) keeps passing unedited.

### 3. The default port changes from 8000 to 6325 (AT-061, AT-067)

**Today:** the app listens on port 8000 inside the Docker image, and both `docker compose up -d` and `deploy/docker/deploy.sh` publish it on host port 8000.

**New:** port **6325** replaces 8000 everywhere: inside the Docker image, as Docker's host port, and in the Proxmox container. `deploy.sh --port` still overrides the host port, as today.

These change together:
- `Dockerfile`: `EXPOSE`, the health check and the start command.
- `docker-compose.yml`: the mapping becomes `6325:6325`.
- `deploy/docker/deploy.sh`: the default host port, the container side of `-p`, and the help text.
- `.github/workflows/ci.yml`: the port mapping and health check URL in the `docker` job.
- `README.md`: every address, `docker run` example and description of the default port.

Past factory records (earlier PRDs, decisions, tasks and reports) are left as they were written.

Examples:
- `docker compose up -d --build` → Mealie Manager is at `http://localhost:6325`, and nothing listens on host port 8000. Mealie stays at `http://localhost:9925`.
- `deploy/docker/deploy.sh --dry-run` → the `docker run` line contains `-p 6325:6325`.
- `deploy/docker/deploy.sh --dry-run --port 9000` → the `docker run` line contains `-p 9000:6325`.
- The image's health check passes with the app listening on 6325 inside the container.
- No use of port 8000 remains in the `Dockerfile`, `docker-compose.yml`, `ci.yml`, `deploy/`, `ct/` or `install/`. In the README it appears only in the one-line upgrade note (Compatibility).

**Acceptance tests affected:** only the port numbers change, and every other assertion stays:
- AT-061 (`tests/acceptance/test_f60_docker_deploy.py`): the expected `docker run` lines and the printed URL.
- AT-067 (`tests/acceptance/test_f66_docker_build_version.py`): `-p 9000:8000` becomes `-p 9000:6325`.

**Other tests affected:** the port numbers in `tests/unit/test_packaging.py` (`EXPOSE`) and `tests/integration/test_docker_deploy.py` (the health check message and the `-p 80:8000` line).

### Unchanged

The app's own behaviour, `deploy/release/version.py` and `release.yml` don't change. In `ci.yml`, the `validate` and `docker` jobs keep their names, because `release.yml` requires both by name, and their steps change only in the port.

## New Features

### 1. One-command install from the Proxmox shell

The user pastes this into the Proxmox VE host's shell, as root:

```
bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"
```

**Structure.** Two scripts, with the file names, layout and conventions of the community repository:
- `ct/mealie-manager.sh` runs on the Proxmox host: sets the defaults, asks the questions, creates the container, and holds the update function (Feature 3).
- `install/mealie-manager-install.sh` runs inside the new container and installs the app.

**Shared scripts.** Both use the community repository's own shared functions, loaded from that repository at run time. They are not copied into this one. The questions, defaults screen, progress messages, storage selection and container creation all come from there.

- The shared container-building function is expected to download the install script from the community repository, where Mealie Manager's does not exist yet. (assumed) While the installer lives in this repository, `ct/mealie-manager.sh` makes that one step use `install/mealie-manager-install.sh` from `robearlam/mealie-manager`, using a setting the shared scripts provide if there is one, and otherwise the smallest possible override. This is kept in one clearly marked block, so that deleting the block is the only change needed for the pull request.
- Before designing this, the factory reads the current community repository (its contribution guide, its templates, the shared functions, and one existing Python app's pair of scripts) and follows what it finds there. If that differs from this PRD on a matter of convention, the community repository wins, and the difference is recorded as a decision.

**Questions.** The standard community menu: default settings, or advanced settings (container ID, hostname, disk, CPU, memory, network bridge, static IP or DHCP, gateway, DNS, VLAN, SSH and so on). No extra Mealie Manager questions are asked: the admin password, the Mealie URL and the API keys are set in the browser, as today.

**Install statistics.** The shared scripts' own install statistics, and any prompt they show about them, are kept as they are. The app itself sends nothing, and the installer adds no statistics of its own. The README mentions it.

**Default container:** unprivileged, Debian 13, 2 CPU cores, 2048 MB memory, 6 GB disk, hostname `mealie-manager`, DHCP, amd64 only (assumed: the same size as Spend Tracker's).

**Finish.** The last lines printed in the Proxmox shell give the URL, with the container's real IP address, in the community scripts' standard closing format.

**How you'd know it works:**
- On a Proxmox host, paste the command and choose default settings → a new unprivileged Debian container named `mealie-manager` is running, and the output ends with a message like:
  ```
  Completed successfully!
  Mealie Manager setup has been successfully initialized!
  Access it using the following URL:
  http://192.168.1.50:6325
  ```
- Open that URL from another machine on the network → the page that sets the admin password.
- Choose advanced settings with static IP `192.168.1.60/24` and gateway `192.168.1.1` → the printed URL is `http://192.168.1.60:6325`.
- Cancel at the first menu → no container is created.
- The install step fails (for example, no internet access in the container) → the script stops with the shared scripts' error message, and never prints a URL.

### 2. Mealie Manager installed in the container

The app is installed and run directly in the container. Docker is not installed or used:

- It installs the **latest GitHub release** of `robearlam/mealie-manager` from its source tarball, never the tip of `main`.
- It builds the same way as the `Dockerfile`: Python 3.12 supplied by `uv`, and `uv sync --locked --no-dev`. The uv version is the one named in the `Dockerfile` of the release being installed (assumed), so the two can't drift.
- The tarball has no git history, so the release's version is passed in with `SETUPTOOLS_SCM_PRETEND_VERSION`, as the `Dockerfile` does.
- It runs as a systemd service, `mealie-manager`, under a dedicated non-root user of the same name, listening on `0.0.0.0:6325`. The start command matches the `Dockerfile`'s `CMD` apart from the install folder. It starts on boot and restarts if it crashes.
- The service keeps the old script's hardening: `NoNewPrivileges=true`, `ProtectSystem=strict`, `ReadWritePaths=/var/lib/mealie-manager` and `PrivateTmp=true`.
- Program files are in `/opt/mealie-manager`, owned by root, and the Python that uv installs is readable by the service user. The database is `/var/lib/mealie-manager/mealie-manager.db`, so replacing the program never touches the data.
- Settings are in `/etc/mealie-manager/env` (owner `root:mealie-manager`, mode `0640`), which updates never change:
  - `MEALIE_MANAGER_SECRET_KEY`: a new random 64-character key made during the install. It is never printed or logged, and never passed as a command argument.
  - `MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager`
  - `TZ`: the container's time zone (assumed).

The app is served over plain HTTP on the local network, so whoever opens it first sets the admin password. The README says to do that straight away, and to put an HTTPS reverse proxy in front of it for anything beyond the home network.

**How you'd know it works:**
- The latest release is `v0.3.0` → the page footer shows `Mealie Manager 0.3.0`, and `http://192.168.1.50:6325/healthz` returns `{"status": "ok", "version": "0.3.0"}`.
- In the container, `systemctl is-active mealie-manager` → `active`; the service's process does not run as root.
- Restart the container → the app comes back at the same URL with its data.
- `stat -c '%U:%G %a' /etc/mealie-manager/env` → `root:mealie-manager 640`, and the key in it appears nowhere in the installer's output.

### 3. Updating

As with other community scripts, running the same script **inside the container** (or the `update` command the shared scripts install) updates the app to the latest release.

- Already on the latest release → it says so and changes nothing.
- A newer release exists → stop the service, copy the database to a backup beside it, install the new release, start the service. Database migrations run on start-up, as today.
- (assumed) Only the most recent backup is kept.
- **Fallback:** the previous version is kept until the new one is confirmed working. If the new release fails to download, build or start (its `/healthz` page doesn't answer within 60 seconds (assumed)), the script puts back the previous version and the database copy taken before the update, starts the service, and exits with an error saying which version is running.
- `/etc/mealie-manager/env` is never changed, so the stored Mealie and AI provider keys stay readable.
- (assumed) While the installer lives in this repository, `update` runs this repository's script, not the community repository's.

**How you'd know it works:**
- Container on `v0.2.0` with saved plans and a Mealie connection, `v0.3.0` published, run `update` → the footer shows `Mealie Manager 0.3.0`, every plan is still present, and the Mealie connection still works.
- Run `update` again → a message that `v0.3.0` is already the latest; the service is not restarted.
- The new release's build fails → the app is running on `v0.2.0` with its data, and the script exits with an error.
- `v0.3.0` installs and migrates the database but its service then fails to start → `v0.2.0` and the pre-update database are put back, the app answers on the same URL with every plan present, and the script exits with an error such as `Update to v0.3.0 failed: v0.2.0 has been restored and is running`.

### 4. Proxmox instructions in the README

The "Proxmox VE LXC" section covers: the install command, the default container size, where the program, data and secret key live, how to update, how to back up, the advice on setting the admin password first and using HTTPS, and a note that the community scripts may offer to send install statistics to their own project. It also says to enter Mealie's own network address as the Mealie URL, for example `http://192.168.1.40:9000`, because `http://mealie:9000` only works inside Docker Compose.

Backing up means Proxmox's own container backup, or `/etc/mealie-manager/env` together with `/var/lib/mealie-manager`.

**How you'd know it works:**
- Example: the section contains exactly `bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"`.
- Example: the section names `/var/lib/mealie-manager`, `/etc/mealie-manager/env`, port `6325` and the command `update`; the folders and port match those in `install/mealie-manager-install.sh`.
- Example: the README no longer contains `docker login ghcr.io` or `create-lxc.sh`.

### 5. MIT licence

A `LICENSE` file at the repository root holds the standard MIT licence text, with the line `Copyright (c) 2026 robearlam` (assumed: the GitHub account name as the holder).

**How you'd know it works:**
- Example: `LICENSE` starts with `MIT License` and contains `Copyright (c) 2026 robearlam`.

## Compatibility

Two breaking changes are allowed: the removal of `deploy/proxmox/create-lxc.sh`, and the default port moving from 8000 to 6325. There is no fallback for port 8000. (assumed) The README's "Docker host" section says in one line that the default port was 8000 before this change, and that `--port 8000` keeps the old address. No data migration is needed, and Docker volumes and env files are unaffected. Moving data from a Docker install to a Proxmox one is not covered.

## Stack Changes

- Bash scripts, following the community repository's conventions.
- `shellcheck`, already a dev dependency through `shellcheck-py`, checks both new scripts in the test suite, as it does for `deploy/docker/deploy.sh`.
- At run time, on the user's Proxmox host and in the container only: the community repository's shared scripts, downloaded from GitHub.
- No new dependencies in the app itself.

## Out of Scope

- Opening the pull request against the community repository. This change only makes the scripts ready for it.
- ARM containers; virtual machines; Proxmox clusters beyond what the shared scripts already handle.
- Setting up HTTPS or a reverse proxy.
- Installing Mealie itself.
- Moving data between a Docker install and a Proxmox one.
- A way to reset a forgotten admin password. The app has none today, and a later change will add it.- Changing the visibility of the repository or the image package: done by the maintainer (see Environment).
- Cleaning the git history or the factory's working files.
- Docker inside the container.

## Environment

- **Going public (maintainer, by hand).** Once this change is built, the maintainer reviews the repository and its git history, then makes the repository and the `ghcr.io/robearlam/mealie-manager` package public. These are two separate settings on GitHub. Both are still private while the factory works, so nothing it builds or tests may depend on them being public. The factory never changes either, never rewrites git history, and adds no clean-up task for them.
- The install command only works once the repository is public and has at least one GitHub release.
- **Testing.** The factory has no Proxmox server. (assumed) A new job in `ci.yml` runs the install and update steps in a clean Debian 13 container with systemd, using a source archive of the commit under test in place of the downloaded release. The pytest suite itself still reaches no network, Docker or Proxmox.
- After making them public, the maintainer publishes a release that includes it, and tests a real install on their own Proxmox server. The factory reports the installer as not yet confirmed on real Proxmox, and does not wait for that test to finish the increment.
- The factory and CI need read access to `github.com` and `raw.githubusercontent.com`. No accounts or secrets are needed.
