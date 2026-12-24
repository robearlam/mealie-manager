# ADR-028: A community-scripts style Proxmox installer, and port 6325

Date: 2026-12-24

## Status

Accepted (RUN-2026-12-24-PROJECT-ARCHREV). Supersedes ADR-026's Proxmox parts (the `create-lxc.sh`
file, the "Proxmox script" section, its testing rule, and "`ci.yml` does not change"), and the
`create-lxc.sh` bullet under "Scripts" in ADR-027. ADR-026's image, Docker script and Docker testing
rules stand, as does the rest of ADR-027.

## Context

PRD 013 replaces the checkout-based Proxmox script with a one-command installer in the style of the
Proxmox community scripts, and moves the default port from 8000 to 6325. The PRD says to read the
current community repository first and to follow it where its conventions differ.

The reference read for this decision is `community-scripts/ProxmoxVE` at
`e7135ac1eab9416b47ff34346570950389166f83` and `community-scripts/core` at
`079776e8192b01544181d2673f008746c26c68bb`, placed by the maintainer in
`factory/increments/13/upstream/` (git-ignored, so a task worktree may not have it; never commit or
copy it). The facts the design needs are stated here.

- The shared functions live in `community-scripts/core`, not in `ProxmoxVE`.
- The shared code fetches `install/<NSAPP>-install.sh` from the "scripts root",
  `COMMUNITY_SCRIPTS_URL`, and passes that variable into the container, where it also decides what
  `/usr/bin/update` runs. `NSAPP` is `APP` lowercased with spaces removed, and it is also the default
  hostname.
- A scripts root outside `community-scripts` raises an "UNOFFICIAL SOURCE" question, default No,
  before the menu. `COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL=1` skips it.
- A ct script bootstraps with `core/build.func`, from `COMMUNITY_SCRIPTS_CORE_DIR` when set,
  otherwise downloaded.

## Decision

### Files

- `ct/mealie-manager.sh` (host; defaults, `update_script`, closing message).
- `install/mealie-manager-install.sh` (container).
- `deploy/proxmox/` is deleted. Both new files are committed with mode `100755`.

They follow the community layout (`ct/mealie.sh` and `install/mealie-install.sh` are the Python
models): the upstream header comment, `catch_errors`, `msg_info`/`msg_ok`/`msg_error`, `$STD`, and no
`set -euo pipefail`. ADR-026's "Both scripts" rules (bash 3.2, `set -euo pipefail`) no longer apply
to them; they still apply to `deploy.sh`.

### The one marked block

At the top of `ct/mealie-manager.sh`, before the two bootstrap lines, between
`# >>> mealie-manager repository (delete this block for the community PR) >>>` and its `<<<` line:

```bash
export COMMUNITY_SCRIPTS_URL="${COMMUNITY_SCRIPTS_URL:-https://raw.githubusercontent.com/robearlam/mealie-manager/main}"
export COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL="${COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL:-1}"
```

This is the setting the shared scripts provide, so there is no function override. It covers the
install script download and `update`. No shared function is copied or redefined. The second line
keeps the PRD's "the same opening questions": the user pasted this repository's own command.
The bootstrap lines are copied from `ct/mealie.sh`.

### `ct/mealie-manager.sh`

- `APP="Mealie-Manager"` (hyphen, as `Paperless-ngx`), so `NSAPP` is `mealie-manager`: the file
  names, hostname, `/usr/bin/update` target and container tags follow from it. The closing line says
  "Mealie Manager" as literal text, matching the PRD's example.
- `var_cpu=2`, `var_ram=2048`, `var_disk=6`, `var_os=debian`, `var_version=13`, `var_arm64=no`,
  `var_unprivileged=1`, `var_tags=recipes`, each as `var_x="${var_x:-value}"`.
- Then `header_info`, `variables`, `color`, `catch_errors`, `update_script`, `start`,
  `build_container`, `description`, and the standard closing lines ending in `http://${IP}:6325`.
- No questions, statistics or checks of its own.

### `install/mealie-manager-install.sh`

1. The standard preamble (`source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"` to `update_os`).
2. `useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mealie-manager`.
3. `fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"` to
   `/opt/mealie-manager`. It records the version, without `v`, in `/root/.mealie-manager`.
4. Read the uv version from the release's `Dockerfile` (`ghcr.io/astral-sh/uv:X.Y.Z`). An empty
   result is an error; it never falls back to the latest uv.
5. `UV_VERSION=<that> PYTHON_VERSION="3.12" setup_uv` with
   `UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python` exported, then in that folder
   `uv sync --locked --no-dev` with `UV_PYTHON_PREFERENCE=only-managed`, `UV_COMPILE_BYTECODE=1` and
   `SETUPTOOLS_SCM_PRETEND_VERSION=<the recorded version>`. Then
   `chown -R root:root` and `chmod -R u=rwX,go=rX` on the program folder.
6. `/var/lib/mealie-manager` (`mealie-manager`, `0750`). `/etc/mealie-manager/env` written under
   `umask 077`, then `root:mealie-manager` `0640`. The key is 32 bytes of `/dev/urandom` as hex,
   piped from `od` straight into the file: never held in a variable (so `dev_mode=trace` cannot show
   it), never an argument. `TZ` is the content of `/etc/timezone`.
7. The unit `mealie-manager.service`, as literal text in the script: `User=mealie-manager`,
   `EnvironmentFile=`, `WorkingDirectory=/opt/mealie-manager`,
   `ExecStart=/opt/mealie-manager/.venv/bin/uvicorn --factory mealie_manager.main:create_app --host 0.0.0.0 --port 6325`,
   `Restart=on-failure`, `NoNewPrivileges=true`, `ProtectSystem=strict`,
   `ReadWritePaths=/var/lib/mealie-manager`, `PrivateTmp=true`, `After=`/`Wants=network-online.target`,
   `WantedBy=multi-user.target`. `systemctl enable -q --now`.
8. Wait up to 60 seconds for `http://127.0.0.1:6325/healthz`; otherwise `msg_error` and exit
   non-zero, so the host prints no URL.
9. `motd_ssh`, `customize`, `cleanup_lxc`.

### Update and fall back (`update_script`)

The community pattern (`check_for_gh_release`, stop, deploy, start), plus the PRD's fallback:

1. `header_info`, `check_container_storage`, `check_container_resources`.
2. If `/opt/mealie-manager.previous` exists, an earlier update was interrupted: restore as in step 6
   before anything else.
3. No `/opt/mealie-manager`: `No Mealie-Manager Installation Found!`. `check_for_gh_release` false:
   its "No update available" message, exit, nothing touched.
4. Stop the service. Delete any older backup, then copy `mealie-manager.db` and its `-wal` and
   `-journal` files with `cp -p` to `mealie-manager.db.backup` (`…backup-wal`, `…backup-journal`).
   Move `/opt/mealie-manager` to `/opt/mealie-manager.previous` and remember the old version.
5. Deploy, build (steps 3 to 5 of the install), start and health-check the new release inside a
   subshell, run with the parent's `set +e` and `trap - ERR` and `set -e` inside, restored
   afterwards. Any failure, including an `exit` inside a shared function, comes back as a status.
   Testing it with `||` or `if` would switch errexit off and is not used.
6. On failure: stop the service, remove `/opt/mealie-manager`, move the previous folder back,
   replace the database files with the backup, write the old version back to
   `/root/.mealie-manager`, remove `/root/.mealie-manager.pending`, start, wait for `/healthz`, and
   exit non-zero with `Update to vX failed: vY has been restored and is running` (or say that it is
   not running).
7. On success remove the previous folder. The database backup stays (the only one).

The env file and the unit are never written by an update. A venv has absolute paths, so the previous
folder is only ever run after being moved back.

### Port 6325

`Dockerfile` (`EXPOSE`, `HEALTHCHECK`, `CMD`), `docker-compose.yml` (`6325:6325`), `deploy.sh`
(default host port, container side of `-p`, help), the `docker` job of `ci.yml` and the README. No
app code changes, and no fallback for 8000. The `Dockerfile` stays the source for the uv version and
start command: a test compares the unit's `ExecStart` with `CMD`, ignoring the install root.

### Testing

- pytest, with no network, Docker or Proxmox: `bash -n` and `shellcheck` on both scripts
  (narrow `disable` directives with a reason, e.g. for sourced remote functions); text checks of the
  install script and `update_script`; and `ct/mealie-manager.sh` run with
  `COMMUNITY_SCRIPTS_CORE_DIR` pointing at a fake `core/build.func` under `tmp_path`, to check the
  defaults, the exported scripts root and the closing URL. A test never runs the install script or
  `update_script`: they write to `/opt` and `/etc`.
- A third `ci.yml` job, `proxmox-install`, running `tests/ci/proxmox-install.sh`: a privileged
  Debian 13 container with systemd; a clone of `community-scripts/core` `main` (what users get);
  `tests/ci/fake-release.func` appended to the clone's `lib/tools.func`, overriding only
  `_forge_release_json`, `_forge_designated_release` and `_download_source_tarball` so that archives
  of the commit under test stand in for releases. The product scripts have no test hook. It runs the
  install script as the host would (`FUNCTIONS_FILE_PATH`, `app=mealie-manager`,
  `APPLICATION=Mealie-Manager`, `COMMUNITY_SCRIPTS_CORE_DIR`), then checks: health and version,
  non-root service, env file mode and no key in the output, restart, update, update again (no
  restart), a release that fails to build, and one that migrates and then fails to start (both
  restore the version and data). It does not name the Mealie image. `release.yml` still requires only
  `validate` and `docker`.

## Consequences

- Differences from the PRD's wording, where the community repository wins: the shared functions come
  from `community-scripts/core`; new scripts are submitted to `community-scripts/DevScripts`, not
  `ProxmoxVE`; uv comes from the shared `setup_uv` (GitHub release), not Astral's installer; the
  container is named `Mealie-Manager` to the shared scripts.
- The installer follows upstream `main`. An upstream change can break it, or the CI job, with no
  change here. The CI shim depends on three private function names.
- Menus, cancel, static IP, container creation and the real release lookup are not proved until the
  maintainer runs it on Proxmox against a public repository with a release.
- An update never rewrites the systemd unit, so a later unit change needs its own update step.
- The community "unofficial source" note is not shown. The marked block goes for the pull request.
- Before going public, the URL in the block answers 404.

## Alternatives Considered

- **Overriding `_pve_fetch_install_script`:** fragile, and it would not move `update`.
- **Leaving the unofficial-source question:** an extra opening question that defaults to Cancel.
- **`APP="Mealie Manager"`:** gives `NSAPP=mealiemanager`, so wrong file names and hostname.
- **Test hooks or path variables in the product scripts:** they would have to be removed for the
  pull request.
- **Pinning `core` in CI:** stable, but hides the breakage users would see.
- **Keeping the previous release through `CLEAN_INSTALL=1` as `ct/mealie.sh` does:** nothing to fall
  back to.
