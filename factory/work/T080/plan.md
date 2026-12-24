# Task Plan — T080: Install on Proxmox with one command

Task: T080
Run: RUN-2026-12-24-T080-PLAN
Date: 2026-12-24

## Goal <!-- required -->

One command on a Proxmox VE host creates a container and installs the latest Mealie Manager release
in it natively, ending with `http://<container-ip>:6325`. The new pair of community-style scripts
replaces `deploy/proxmox/create-lxc.sh`, and a CI job proves the install script in a Debian 13
container with systemd (PRD 013 features 1 and 2, change 1; ADR-028).

## Acceptance Criteria <!-- required -->

Turns on **AT-071** (`tests/acceptance/test_f70_proxmox_install.py`, 9 tests) and **AT-073**
(`tests/acceptance/test_f72_proxmox_ci_job.py`, 3 tests).

1. `ct/mealie-manager.sh` and `install/mealie-manager-install.sh` exist, are mode `100755` in git,
   pass `bash -n` and `shellcheck` with no output, and contain no `8000`. `deploy/proxmox/` is gone.
2. Run against the fake `build.func`, the ct script builds `APP=Mealie-Manager`
   (`NSAPP=mealie-manager`) with 2 CPU, 2048 MB, 6 GB, Debian 13, amd64 only, unprivileged. It
   exports `COMMUNITY_SCRIPTS_URL` (this repository's raw `main`) and
   `COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL=1` from the one marked block. Its last three lines are the
   closing lines ending in `http://<IP>:6325`. A failed build prints no URL and exits non-zero.
3. `update_script` says updating is not supported yet, exits non-zero and changes nothing.
4. The install script installs the latest release tarball, builds it with the uv version from that
   release's `Dockerfile`, creates the service user, data folder, private env file and hardened
   unit, and fails if `/healthz` does not answer within 60 seconds.
5. No shared function is copied or redefined in `ct/` or `install/`; the product scripts have no
   test hook; each `shellcheck disable` is on one line's scope and has a reason.
6. `ci.yml` has a `proxmox-install` job beside `validate` and `docker` (names unchanged, no new
   trigger, no publishing) that checks health and version, non-root service, env file owner and mode,
   no key in the output, and a container restart.
7. No pytest test runs the install script or reaches the network, Docker or Proxmox.
8. `factory/validate all` passes.
9. The task record says the installer is **not yet confirmed on real Proxmox**, and that
   `proxmox-install` can only be proved in GitHub CI.

## Design <!-- required -->

No UI, HTTP route, data model or app code change. The surface is two shell scripts and one CI job.

### `ct/mealie-manager.sh` (order matters)

1. `#!/usr/bin/env bash`.
2. The marked block, exactly (these two variable names must appear nowhere else in the file, not
   even in comments):

   ```bash
   # >>> mealie-manager repository (delete this block for the community PR) >>>
   export COMMUNITY_SCRIPTS_URL="${COMMUNITY_SCRIPTS_URL:-https://raw.githubusercontent.com/robearlam/mealie-manager/main}"
   export COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL="${COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL:-1}"
   # <<< mealie-manager repository <<<
   ```

3. The two bootstrap lines (`_cs_boot=...`, `source "$_cs_boot" ... || source <(curl ...)`), copied
   from `ct/mealie.sh` lines 2-3 (below, if the upstream copy is not in the worktree):

   ```bash
   _cs_boot="${COMMUNITY_SCRIPTS_CORE_DIR:-$(dirname "${BASH_SOURCE[0]}")/../../core}/core/build.func"
   source "$_cs_boot" 2>/dev/null || source <(curl -fsSL "${COMMUNITY_SCRIPTS_CORE_URL:-https://raw.githubusercontent.com/community-scripts/core/main}/core/build.func")
   ```

4. Header comment: `# Copyright (c) 2021-2026 community-scripts ORG`, `# Author: robearlam`,
   `# License: MIT | https://github.com/community-scripts/ProxmoxVE/raw/main/LICENSE`,
   `# Source: https://github.com/robearlam/mealie-manager`.
5. `APP="Mealie-Manager"`, then `var_tags` (`recipes`), `var_cpu` (2), `var_ram` (2048),
   `var_disk` (6), `var_os` (debian), `var_version` (13), `var_arm64` (no), `var_unprivileged` (1),
   each as `var_x="${var_x:-value}"`.
6. `header_info "$APP"`, `variables`, `color`, `catch_errors`.
7. `function update_script() {` (that exact form, closing `}` in column 1): `header_info`, then
   `msg_error "Updating Mealie Manager is not supported yet. Nothing was changed."`, then `exit 1`.
8. `start`, `build_container`, `description`.
9. Closing, as upstream:

   ```bash
   msg_ok "Completed successfully!\n"
   echo -e "${CREATING}${GN}Mealie Manager setup has been successfully initialized!${CL}"
   echo -e "${INFO}${YW}Access it using the following URL:${CL}"
   echo -e "${GATEWAY}${BGN}http://${IP}:6325${CL}"
   ```

Top level stays bash 3.2 clean. No `set -euo pipefail`, no questions or checks of its own.

### `install/mealie-manager-install.sh`

Same shebang and header comment. Wrap each step in `msg_info` / `msg_ok`; run noisy commands
through `$STD`. `catch_errors` turns on `set -Ee -o pipefail`, so a command that may legitimately
find nothing must not return non-zero. The word `docker` (lower case) must not appear outside
comments.

1. `source /dev/stdin <<<"$FUNCTIONS_FILE_PATH"`, `color`, `verb_ip6`, `catch_errors`,
   `setting_up_container`, `network_check`, `update_os`.
2. `useradd --system --user-group --no-create-home --shell /usr/sbin/nologin mealie-manager`
   (one line).
3. `fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"`. It deploys
   to `/opt/mealie-manager` and writes the version without `v` to `$HOME/.mealie-manager`.
4. Read the uv version with `sed -n` from `/opt/mealie-manager/Dockerfile`, matching
   `ghcr\.io/astral-sh/uv:X.Y.Z` (use `|` as the sed delimiter; take the first match). If empty:
   `msg_error` and `exit 1`. `sed` rather than `grep`, so no match reaches the message instead of
   the ERR trap. Name no uv version anywhere in the scripts.
5. `export UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python` (literal, unquoted);
   `UV_VERSION="$uv_version" PYTHON_VERSION="3.12" setup_uv`; `cd /opt/mealie-manager || exit 1`;
   `UV_PYTHON_PREFERENCE=only-managed UV_COMPILE_BYTECODE=1
   SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.mealie-manager")" $STD uv sync --locked --no-dev`
   (one command, `uv sync --locked --no-dev` contiguous). Then
   `chown -R root:root /opt/mealie-manager` and `chmod -R u=rwX,go=rX /opt/mealie-manager`.
6. `install -d -m 0750 -o mealie-manager -g mealie-manager /var/lib/mealie-manager`;
   `install -d -m 0755 /etc/mealie-manager`. In a subshell with `umask 077`, redirect one group into
   `/etc/mealie-manager/env`:
   - `printf 'MEALIE_MANAGER_SECRET_KEY='`
   - `od -An -N32 -tx1 /dev/urandom | tr -d ' \n'`
   - a newline, then `MEALIE_MANAGER_DATA_DIR=/var/lib/mealie-manager`
   - `printf 'TZ=%s\n' "$(cat /etc/timezone)"`

   Then `chown root:mealie-manager` and `chmod 0640`. The key is never assigned to a variable,
   passed as an argument, or read back.
7. Write `/etc/systemd/system/mealie-manager.service` with a quoted heredoc (`<<'EOF'`, no
   indentation):

   ```ini
   [Unit]
   Description=Mealie Manager
   After=network-online.target
   Wants=network-online.target

   [Service]
   User=mealie-manager
   EnvironmentFile=/etc/mealie-manager/env
   WorkingDirectory=/opt/mealie-manager
   ExecStart=/opt/mealie-manager/.venv/bin/uvicorn --factory mealie_manager.main:create_app --host 0.0.0.0 --port 6325
   Restart=on-failure
   NoNewPrivileges=true
   ProtectSystem=strict
   ReadWritePaths=/var/lib/mealie-manager
   PrivateTmp=true

   [Install]
   WantedBy=multi-user.target
   ```

   Then `systemctl enable -q --now mealie-manager`.
8. Poll `curl -fsS --max-time 2 http://127.0.0.1:6325/healthz` every 2 seconds against a 60 second
   deadline (bash `SECONDS`). On timeout: `msg_error "Mealie Manager did not answer on /healthz
   within 60 seconds. See: journalctl -u mealie-manager"` and `exit 1`.
9. `motd_ssh`, `customize`, `cleanup_lxc`.

### `tests/ci/fake-release.func`

Defines exactly three functions, each starting in column 1 as `name() {`. A header comment says it
is appended to the shared `lib/tools.func` in CI only. All read from `/opt/fake-release`, whose file
`latest` holds the tag (`v0.1.0`).

- `_forge_release_json forge repo version tag_prefix outfile`: first
  `_forge_require_jq "$2" || return $?`, then write
  `{"tag_name":"<latest>","draft":false,"prerelease":false}` to `$5`.
- `_forge_designated_release forge base repo_path outfile`: write the same JSON to `$4`, return 0.
  T081's `check_for_gh_release` uses this one.
- `_download_source_tarball url dest`: `cp "/opt/fake-release/${1##*/}" "$2"` (the shared URL ends
  in `/archive/refs/tags/<tag>.tar.gz`).

### `tests/ci/proxmox-install.sh` (CI only, `set -euo pipefail`)

Run from the checkout on an Ubuntu runner.

1. `mktemp -d` work folder; an EXIT trap that, on failure, prints
   `journalctl -u mealie-manager -n 100` from the container, then removes the container.
2. `git clone --depth 1 https://github.com/community-scripts/core` into the work folder (`main`);
   append `fake-release.func` to its `lib/tools.func`.
3. `git archive --format=tar.gz --prefix=mealie-manager-0.1.0/ -o <work>/releases/v0.1.0.tar.gz HEAD`
   (on one line, `git ... archive`; the shared deploy code needs the single top folder). Write
   `v0.1.0` to `<work>/releases/latest`.
4. `docker build` from a heredoc: `FROM debian:13`, install `systemd systemd-sysv dbus
   ca-certificates curl tzdata iproute2`, `STOPSIGNAL SIGRTMIN+3`, `CMD ["/sbin/init"]`.
5. `docker run -d --privileged --cgroupns=host -v /sys/fs/cgroup:/sys/fs/cgroup:rw --tmpfs /run
   --tmpfs /run/lock`; wait (bounded) until `systemctl is-system-running` answers `running` or
   `degraded`.
6. `docker cp` the clone to `/opt/cs-core`, the releases to `/opt/fake-release`, the install script
   to `/root/mealie-manager-install.sh`.
7. `docker exec` with `-e app=mealie-manager -e APPLICATION=Mealie-Manager
   -e COMMUNITY_SCRIPTS_CORE_DIR=/opt/cs-core -e DIAGNOSTICS=no -e VERBOSE=yes -e CTTYPE=1
   -e PCT_OSTYPE=debian -e PCT_OSVERSION=13 -e tz=Europe/London -e TERM=dumb`, running
   `bash -c 'export FUNCTIONS_FILE_PATH="$(cat /opt/cs-core/lxc/install.func)"; bash /root/mealie-manager-install.sh'`,
   output piped through `tee install.log`.
8. Checks, each failing with a message:
   - `/healthz` returns `"status":"ok"` and `"version":"0.1.0"`.
   - `systemctl is-active` and `is-enabled` for `mealie-manager`; the `Uid:` in
     `/proc/<MainPID>/status` equals `id -u mealie-manager` and is not 0.
   - `stat -c '%U:%G %a'` of the env file is `root:mealie-manager 640`; the `TZ=` line matches
     `/etc/timezone`; `/opt/mealie-manager` is owned by root.
   - The key is 64 hex characters. Then search for it, patterns supplied by file or stdin
     (`grep -F -f`), never as an argument and never echoed: `install.log`, the container's `/tmp`
     and `/var/log`, and `journalctl` output.
   - `docker restart`, wait for systemd and `/healthz` (bounded, 60 s), same version, and
     `/var/lib/mealie-manager/mealie-manager.db` exists.

Leave the script easy for T081 to extend (small functions such as `run_in_ct` and `wait_healthy`).

### `.github/workflows/ci.yml`

Add job `proxmox-install` (`name: proxmox-install`, `runs-on: ubuntu-latest`,
`timeout-minutes: 20`): `actions/checkout@v4`, then `run: bash tests/ci/proxmox-install.sh`. It must
not name the Mealie image (`tests/unit/test_packaging.py` allows one mention) or contain `8000`.

## Approach <!-- required -->

Follow the upstream `ct/mealie.sh` / `install/mealie-install.sh` layout and lean on the shared
functions for container creation, release download, uv and cleanup. Our scripts only hold what is
specific to Mealie Manager. The upstream copy in `factory/increments/13/upstream/` is git-ignored and
may be missing from the Build worktree; this plan states every shared name needed. Do not copy from
it into the repository beyond the conventions above. If something else is needed and it is not there,
say so rather than guess.

Files:

| File | Change |
|---|---|
| `ct/mealie-manager.sh` | new, executable |
| `install/mealie-manager-install.sh` | new, executable |
| `tests/ci/proxmox-install.sh`, `tests/ci/fake-release.func` | new |
| `.github/workflows/ci.yml` | add the third job |
| `deploy/proxmox/create-lxc.sh` | delete (`git rm`) |
| `tests/acceptance/test_f61_proxmox_lxc.py`, `test_f67_proxmox_version.py`, `tests/integration/test_proxmox_usage.py` | delete |
| `tests/fakes/fake_host.py` | drop `pct`, `pveam`, `pvesh` from `_COMMANDS` and the docstring sentence about them |
| `tests/integration/test_fake_host.py` | drop the `pct` assertion; rename to `test_lookups_answer` |
| `tests/acceptance/test_f70_*.py`, `test_f72_*.py` | remove only the `skip` markers |

Set the executable bit with `chmod +x` before `git add` (check with `git ls-files -s`).
`README.md` is not touched (T082), so it keeps naming `create-lxc.sh`; `test_f62` still passes.

## Slices <!-- required -->

1. `ct/mealie-manager.sh`; remove the skips on the ct tests in `test_f70` (`default_container`,
   `finishes_with_the_url`, `a_failed_install`, `one_marked_block`) and get them passing.
2. `install/mealie-manager-install.sh`; remove the remaining `test_f70` skips, except
   `the_old_script_is_gone` until slice 3. Run shellcheck on both and add narrow directives.
3. Delete `deploy/proxmox/` and the three old test files; trim `FakeHost` and its test; enable the
   last `test_f70` test.
4. `tests/ci/fake-release.func`, `tests/ci/proxmox-install.sh`, the `ci.yml` job; enable
   `test_f72`.
5. `factory/validate all`; write the task record with the not-confirmed-on-Proxmox note.

## Test Plan <!-- required -->

| Criterion | Proof |
|---|---|
| 1 | `test_f70_the_old_script_is_gone_and_both_new_scripts_are_clean` (check the git mode by hand with `git ls-files -s`) |
| 2 | `test_f70_default_container`, `_finishes_with_the_url_on_6325`, `_a_failed_install_prints_no_url`, `_one_marked_block_points_at_this_repository` |
| 3 | Review of `update_script` (no test may run it) |
| 4 | `test_f70_installs_the_latest_release_natively_like_the_dockerfile`, `_service_runs_as_its_own_user_with_hardening`, `_private_env_file_with_a_key_that_is_never_held_or_passed`; behaviour in the `proxmox-install` job |
| 5 | `test_f70_shared_functions_are_loaded_and_not_copied`, `test_f72_the_shim_replaces_only_the_release_lookup_and_download`, review of each directive |
| 6 | `test_f72_ci_has_a_proxmox_install_job_beside_validate_and_docker`, `_runs_the_install_script_in_a_container_with_systemd`; the job itself in GitHub CI |
| 7 | `FakeBuildFunc` stubs `curl`; nothing in pytest invokes the install or CI script (only `bash -n`) |
| 8 | `factory/validate all` |
| 9 | Task record |

The `proxmox-install` job cannot be run by pytest or in the sandbox. Its first real run is on the
pull request: read its log there, and fix failures before the task is called done.

## Risks

- The CI job may fail on details that show only in a real container (systemd in Docker, something the
  shared functions expect from a Proxmox host). Fix in the CI script or the install script; never
  add a test hook to the product scripts.
- `core` is cloned from `main` and the shim depends on three private function names, so an upstream
  change can break the job (accepted in ADR-028).
- `shellcheck` will likely report `SC2034` (variables read by `build.func`), `SC1090`/`SC1091`
  (sourced shared files) and `SC2329` (`update_script` invoked indirectly). Put each directive
  directly above its line with a reason; no file-wide disable.
- `ProtectSystem=strict` and `PrivateTmp` in an unprivileged LXC, the menus, container creation and
  the real release lookup are unproved until the maintainer runs it on Proxmox.
- The one-line command returns 404 until the repository is public and has a release.

## Decisions

- `update_script` in this task prints "Updating Mealie Manager is not supported yet. Nothing was
  changed." and exits 1: a zero exit would let the shared exit trap run its update cleanup.
- The CI shim calls the shared `_forge_require_jq`, because the function it replaces is what installs
  `jq`.
- The CI job builds its own systemd image from `debian:13`, serves the commit as release `v0.1.0`
  from `/opt/fake-release`, and installs with `VERBOSE=yes`, so the key check covers all output.
