# Build Record — T081: Update the container, falling back if it fails

Task: T081
Run: RUN-2026-12-24-T081-BUILD-2
Date: 2026-12-24

## Summary

Fix pass for the `proxmox-install` CI failure. The first update stopped in the shared
`check_container_storage`: inside the test container `/` is the runner's disk, which was 83% full,
and the check refuses an unattended update over 80%. The install and restart checks before it
passed. The update itself never ran.

The fix is in `tests/ci/proxmox-install.sh` only:

- `shim_root_disk_usage` puts `/usr/local/bin/df` in the test container. It answers exactly
  `df / -P` with 10% used and passes every other call to `/usr/bin/df`. The real shared check still
  runs.
- `run_update` sets `var_cpu=1` and `var_ram=1`, so `check_container_resources` (exit 113) cannot
  depend on the runner's size.

Both cover all four update scenarios. No scenario or assertion changed, and no product script or
workflow changed. The plan suggested freeing space on the runner; that would still depend on the
runner, so a shim was used instead (recorded in `factory/decisions.md`).

The `curl: (22) ... 404` lines are the shared `get_header` looking for this app's ASCII banner in
`community-scripts/core` (`headers/ct/mealie-manager`, then `headers/ct/pve/mealie-manager`). The
app is not upstream, so neither exists and the fallback banner is printed. There is one pair per
`header_info` call, two per update run. They do not affect the run, so nothing changed.

**Unverified: nothing past the storage check has ever run.** There is no Docker here. The four
scenarios, the two shims' effect and the update code in `ct/mealie-manager.sh` run first in the next
CI run. I read the path against the copy of the shared functions in
`factory/increments/13/upstream/core` (`start`, the two checks, `check_for_release`,
`fetch_and_deploy_release`, `setup_uv`, `silent`, `error_handler`, `on_exit`) and found no other
blocker. That is reading, not execution, not every helper was read, and CI clones upstream `main`,
which may differ.

Also not exercised by any test, CI included: the interrupted-update recovery, a failed release
check, a failed backup, a failed download, and the "is not running" message.

## Files Changed

- `tests/ci/proxmox-install.sh` (`shim_root_disk_usage`; `var_cpu` and `var_ram` in `run_update`)
- `factory/decisions.md` (one entry)

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` | PASS 3/3: ruff check clean, 278 files formatted; mypy no issues in 272 files; pytest 2048 passed, 27 skipped, 12 deselected |

The skips shown are contract tests (`MEALIE_TEST_URL` unset); the rest of the skip list was not
shown. `shellcheck` was not run on `tests/ci/proxmox-install.sh`; `test_f72_proxmox_ci_job.py`
checks its syntax with `bash -n`.

## Acceptance Tests Enabled

- AT-072 (`tests/acceptance/test_f71_proxmox_update.py`, 5 tests), enabled in the first Build pass
  and unchanged here.

## Assumptions and Follow-ups

- `df` is found on `PATH` ahead of `/usr/bin` in `docker exec`. If upstream changes the command its
  storage check runs, the shim passes it through and the real check applies again.
- `factory/work/T081/ci-failure.log` is left untracked.
- The build steps are in both `install/mealie-manager-install.sh` and `mm_build_release`; a change
  to one needs the other.
- `README.md` is T082.

## Standards Additions

None.
