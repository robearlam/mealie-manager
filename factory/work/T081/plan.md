# Task Plan — T081: Update the container, falling back if it fails

Task: T081
Run: RUN-2026-12-24-T081-PLAN
Date: 2026-12-24

## Goal

Running `ct/mealie-manager.sh` inside the container (or `update`) installs the latest release. If the
download, build or start fails, the previous program and database are put back, the service runs
again and the script says which version is running. Settings and keys are never touched.

## Acceptance Criteria

1. **AT-072** (`tests/acceptance/test_f71_proxmox_update.py`) is enabled by deleting its five skip
   markers, with nothing else changed, and passes.
2. Already on the latest release: the shared "No update available" message, exit 0, the service is
   not restarted (same `MainPID` and start time), and no program, database or version file changes.
3. A newer release: the service is stopped, the database (with any `-wal` and `-journal`) is backed
   up beside itself as the only backup, the release is deployed and built, the service starts and
   answers `/healthz`, the footer and `/healthz` show the new version, and existing data is present.
   Afterwards there is no `/opt/mealie-manager.previous` and no `/root/.mealie-manager.pending`.
4. A failed download, build or start (no `/healthz` answer within 60 seconds) restores the previous
   program, database and version file, leaves the service running, prints
   `Update to vX failed: vY has been restored and is running` and exits non-zero. If it does not
   answer after the restore, the message says it is not running.
5. An interrupted update (`/opt/mealie-manager.previous` exists) is restored before anything else.
6. An update never writes the environment file or the systemd unit.
7. A release check that itself fails (no network, API error) changes nothing and exits non-zero.
8. The `proxmox-install` job runs four update scenarios (newer release; update again; build fails;
   migrates then fails to start) and checks version and data after each.
9. No pytest test runs `update_script`; `factory/validate all` passes.

## Design

The only surface is the script's output and the files in the container. No UI, route, data model or
app code change.

**Messages** (`vX` is the new release, `vY` the previous one):

| Case | Output | Exit |
|---|---|---|
| not installed | `No ${APP} Installation Found!` | 0 (community `exit`) |
| up to date | printed by `check_for_gh_release` | 0 |
| check failed | printed by `check_for_gh_release` | its status |
| success | `msg_ok "Updated successfully!"` | 0 |
| backup or move failed | `Update to vX failed: vY has been restored and is running` (or the next row's text) | 1 |
| failed, restored | `Update to vX failed: vY has been restored and is running` | 1 |
| failed, not running | `Update to vX failed: vY is not running. See: journalctl -u mealie-manager, then run update again` | 1 |
| interrupted earlier | `msg_warn "An earlier update was interrupted; restoring vY"`, then continue; on failure `vY could not be restored and is not running` | 1 on failure |

**Files during an update**

| Path | Meaning |
|---|---|
| `/opt/mealie-manager.previous` | the old program; its existence means "not confirmed, restore it" |
| `/opt/mealie-manager.discard` | the old program after success, being deleted |
| `/var/lib/mealie-manager/mealie-manager.db.backup`, `.backup-wal`, `.backup-journal` | the one backup; kept after success |
| `/root/.mealie-manager` | installed version, no `v` (written by the shared deploy) |
| `/root/.mealie-manager.previous` | old version, written before the program folder is moved |
| `/root/.mealie-manager.pending` | shared deploy's marker; the update must remove it itself |

## Approach

Only two product and CI files change: `ct/mealie-manager.sh` and `tests/ci/proxmox-install.sh`. Plus
the skip markers in the acceptance test. `install/mealie-manager-install.sh`, `fake-release.func`,
`ci.yml` and app code stay as they are.

### `ct/mealie-manager.sh`

Keep everything outside `update_script` as it is. Add helpers between `catch_errors` and
`update_script`, prefixed `mm_`. No line of the file, comments included, may contain
`/etc/mealie-manager`, `/etc/systemd`, `MEALIE_MANAGER_SECRET_KEY`, `8000` or a uv version number
(AT-071, AT-072 read the whole text). Use literal paths, as the tests look for them.

- `mm_wait_healthy`: `curl -fsS --max-time 2 http://127.0.0.1:6325/healthz` every 2 s with a
  `SECONDS + 60` deadline, as in the install script. Explicit `return 0` / `return 1`.
- `mm_build_release` (copy of the install script's build, lines 23 to 40): uv version by the same
  `sed` from `/opt/mealie-manager/Dockerfile`, empty is `msg_error` and `return 1`;
  `export UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python`;
  `UV_VERSION="$uv_version" PYTHON_VERSION="3.12" setup_uv`; `cd /opt/mealie-manager`;
  `UV_PYTHON_PREFERENCE=only-managed UV_COMPILE_BYTECODE=1 SETUPTOOLS_SCM_PRETEND_VERSION="$(<"$HOME/.mealie-manager")" $STD uv sync --locked --no-dev`;
  `chown -R root:root` and `chmod -R u=rwX,go=rX`.
- `mm_deploy_release` (runs only inside the subshell):
  `fetch_and_deploy_gh_release "mealie-manager" "robearlam/mealie-manager" "tarball"`,
  `mm_build_release`, `systemctl start mealie-manager`, then `mm_wait_healthy`; on failure
  `msg_error`, `journalctl -u mealie-manager -n 50 --no-pager >&2 || true`, `return 1`.
- `mm_backup` (each step `|| return 1`; use `if` blocks for optional files): remove
  `/opt/mealie-manager.discard` and the old `.backup*` files; `cp -p` the database and, if present,
  `-wal` and `-journal`; `cp "$HOME/.mealie-manager" "$HOME/.mealie-manager.previous"`; last,
  `mv /opt/mealie-manager /opt/mealie-manager.previous`.
- `mm_restore_previous` (every step `|| return 1`, it runs where errexit does not apply):
  1. `systemctl stop mealie-manager` (failure ignored).
  2. Only if `mealie-manager.db.backup` exists: `rm -f` the database, `-wal`, `-shm`, `-journal`;
     `cp -p` the backup files back.
  3. Copy `$HOME/.mealie-manager.previous` over `$HOME/.mealie-manager` if it exists; remove
     `$HOME/.mealie-manager.pending`.
  4. If `/opt/mealie-manager.previous` exists: `rm -rf /opt/mealie-manager`, then `mv` the previous
     folder back. This is last, so an interrupted restore is done again next time.
  5. `systemctl reset-failed mealie-manager || true`, `systemctl start mealie-manager`,
     `mm_wait_healthy`.

  If `mm_backup` itself fails, do **not** call `mm_restore_previous`: the backup may be partial and
  the database and program are still the old ones. Just `systemctl start mealie-manager`,
  `mm_wait_healthy`, print the matching message and `exit 1`.

`update_script`, in order (every path ends in `exit`):

1. `header_info`, `check_container_storage`, `check_container_resources`.
2. If `/opt/mealie-manager.previous` exists: read `$HOME/.mealie-manager.previous`, warn,
   `mm_restore_previous`; on failure message and `exit 1`.
3. No `/opt/mealie-manager` directory: `No ${APP} Installation Found!`, `exit`.
4. `local rc=0; check_for_gh_release "mealie-manager" "robearlam/mealie-manager" || rc=$?`.
   `rc` 1: `exit 0`. Any other non-zero: `exit "$rc"`.
5. `old="$(<"$HOME/.mealie-manager")"`, `new="${CHECK_UPDATE_RELEASE#v}"` (add a
   `# shellcheck disable=` with its reason if shellcheck reports the variable).
6. `msg_info`, `systemctl stop mealie-manager`, `msg_ok`; `mm_backup` as above.
7. Run the deploy (ADR-028 step 5):

   ```bash
   set +e
   trap - ERR
   (
     set -e
     mm_deploy_release
   )
   status=$?
   set -e
   trap 'error_handler' ERR
   stop_spinner
   ```

   The subshell must never be tested with `||` or `if`, and nothing may be placed on its line.
8. `status` non-zero: print the end of the shared log
   (`tail -n 20 "$(get_active_logfile)" >&2 || true`), because a `$STD` failure inside the subshell
   prints nothing; `if mm_restore_previous` print "restored and is running", else "is not running";
   `exit 1`.
9. Success: `mv /opt/mealie-manager.previous /opt/mealie-manager.discard` (the commit point);
   `rm -f "$HOME/.mealie-manager.pending" "$HOME/.mealie-manager.previous"`;
   `rm -rf /opt/mealie-manager.discard`; `msg_ok "Updated successfully!"`; `exit`.

**Why `.pending` must be removed here:** `fetch_and_deploy_gh_release` writes it, and the shared
`on_exit` removes it only when `_CS_DEPLOYED=1`. That is set inside the subshell, so the parent
never sees it. Left behind, `check_for_gh_release` reports "the last run did not finish" and the
next update redeploys and restarts (breaks criterion 2).

### `tests/ci/proxmox-install.sh`

Append after the existing checks. Keep what the script proves today.

- Served versions become `999.0.0` (install), `999.0.1`, `999.0.2`, `999.0.3`, so a real release
  lookup (shim not used) cannot pass. `$version` is the expected running version and is updated per
  scenario. Give the archive name and prefix their own variables, not `$version`.
- Copy `ct/mealie-manager.sh` to `/root/mealie-manager.sh`.
- `publish <v> [mutation]`: build `v<v>.tar.gz` from `git archive HEAD` with prefix
  `mealie-manager-<v>/` (for a mutation: extract on the runner, edit, re-tar), `docker cp` it to
  `/opt/fake-release/` and write `v<v>` to `/opt/fake-release/latest`.
- `run_update`: `docker exec -e PHS_SILENT=1 -e DIAGNOSTICS=no -e TERM=dumb -e COMMUNITY_SCRIPTS_CORE_DIR=/opt/cs-core "$ct" bash /root/mealie-manager.sh 2>&1 | tee "$work/update.log"`.
  `PHS_SILENT=1` is what takes the shared `start` function down the update path without a menu.
- Data markers: `add_marker <text>` and `check_markers <expected list>` use
  `runuser -u mealie-manager -- /opt/mealie-manager/.venv/bin/python -c ...` on a `ci_marker` table
  in the database.
- Record `sha256sum` of the env file and the unit before the first update.
- `check_updated_state`, after every scenario: `wait_healthy` (status and `$version`),
  `check_service`, all markers present, `/root/.mealie-manager` equals `$version`, both checksums
  unchanged, no `.previous` or `.discard` folder, no `.pending` file.

Scenarios:

1. **Newer:** add marker, publish `999.0.1`, `run_update` succeeds, log has
   `Updated successfully!`, the `.backup` file exists.
2. **Again:** note `systemctl show -p MainPID -p ActiveEnterTimestampMonotonic mealie-manager`,
   `run_update` succeeds, log has `No update available`, those values are unchanged.
3. **Build fails:** add marker, publish `999.0.2` with `uv.lock` overwritten by a line of junk;
   `run_update` must fail; log has
   `Update to v999.0.2 failed: v999.0.1 has been restored and is running`.
4. **Migrates, then fails to start:** add marker, publish `999.0.3` with
   (a) a new Alembic revision `ci_fail` creating table `ci_migrated`, its `down_revision` taken from
   the number of the highest `versions/NNNN_*.py` (not hard-coded), and
   (b) appended to `src/mealie_manager/main.py`:

   ```python
   _ci_create_app = create_app


   def create_app() -> FastAPI:
       _ci_create_app()
       raise RuntimeError("CI: this release fails to start")
   ```

   `run_update` must fail with the same message for `v999.0.3`; the journal contains the
   `CI:` line (so the migration ran); `ci_migrated` is not in the restored database.

## Slices

1. `ct/mealie-manager.sh`: the helpers and the new `update_script`; delete the five skip markers;
   run `uv run pytest tests/acceptance/test_f71_proxmox_update.py tests/acceptance/test_f70_proxmox_install.py`.
2. `tests/ci/proxmox-install.sh`: versions, `publish`, markers and the four scenarios; `bash -n` and
   `shellcheck` it.
3. `factory/validate all`. Then read the `proxmox-install` log on the PR: T080 noted the job had
   never run, so fix what it shows.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | AT-072, five tests |
| 2 | CI scenario 2 |
| 3 | CI scenario 1 (health, version, markers, backup, leftovers) |
| 4 | CI scenario 3 (build) and 4 (start, database restored); AT-072 message test. The download failure and the "not running" message share the path and are checked by reading |
| 5 | Review of `update_script` and `mm_restore_previous` (not in the four scenarios) |
| 6 | AT-072 `never_touches`; CI checksums |
| 7 | Review |
| 8 | AT-073 (still passes); the green `proxmox-install` job |
| 9 | No test calls `update_script`; `factory/validate all`; AT-071 (shellcheck, ct run with the fake) |

## Risks

- The `proxmox-install` job is the only run of this code and cannot run in the factory (no Docker or
  network). The log on the PR is the evidence; green pytest is not.
- `check_container_storage` exits 114 unattended when `/` is over 80% full. In CI that is the
  runner's disk. If it trips, free space in the job's steps; do not add a hook to the product script.
- `detect_lxc_platform` in a privileged Docker container is assumed not to report `pve` or `incus`.
  If `start` refuses, fix it in the CI harness environment only.
- The design relies on shared-function behaviour read from the maintainer's copy (`.pending`,
  `silent()`, `start`). Upstream `main` can change it (ADR-028 Consequences).
- Ctrl-C or a power loss mid-update leaves the service stopped until `update` is run again.
- The interrupted-update recovery is not exercised by any test.
- The build steps are duplicated between the two scripts; a change to one needs the other.

## Decisions

1. A successful update removes `/root/.mealie-manager.pending` itself, because the shared cleanup
   cannot see the deploy made in the subshell.
2. Success is committed by renaming the previous folder to `.discard` before deleting it, so an
   interrupted delete is never restored as a broken program.
3. A restore puts the database and version back first and moves the program folder last, so an
   interrupted restore is repeated.
4. The old version is kept in `/root/.mealie-manager.previous` during an update, so recovery can
   name and record it.
5. A failed backup or move restarts the untouched service without restoring a partial backup, and
   reports the update as failed.
6. A failed release check exits with its status; "up to date" exits 0.
7. The restore runs `systemctl reset-failed` before starting, so a crash loop's start limit cannot
   block the old version.
8. CI serves versions 999.0.x, so the job fails if the release shim is not used (T080 follow-up).
   The install script's journal output (the other half of that follow-up) stays out of scope.
