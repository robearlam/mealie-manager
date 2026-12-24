# Build Record — T081: Update the container, falling back if it fails

Task: T081
Run: RUN-2026-12-24-T081-BUILD
Date: 2026-12-24

## Summary

`update_script` in `ct/mealie-manager.sh` now installs the latest release. It backs up the database,
keeps the old program in `/opt/mealie-manager.previous`, deploys and builds in a subshell, and waits
for `/healthz`. On failure it restores the program, database and version file and says which version
is running. It first restores an interrupted update, and it removes
`/root/.mealie-manager.pending` itself on success.

`tests/ci/proxmox-install.sh` now serves versions 999.0.x and runs four update scenarios after the
install checks: a newer release, updating again, a build failure, and a release that migrates and
then fails to start.

**The update code has not been executed.** No pytest test runs `update_script`, and the
`proxmox-install` job needs Docker and the network. Its first run is on the pull request (T080's
notes say the job had never run). Read that log before calling the task done; criteria 2, 3, 4 and 8
rest on it. The scripts were checked against the shared functions in
`factory/increments/13/upstream/core` by reading.

Not exercised by any test, CI included: the interrupted-update recovery, a failed release check, a
failed backup, a failed download, and the "is not running" message.

No workflow file changed; the existing `proxmox-install` job runs the longer script.

## Files Changed

- `ct/mealie-manager.sh` (the `mm_` helpers and the new `update_script`)
- `tests/ci/proxmox-install.sh` (versions 999.0.x, `publish`, data markers, the four scenarios)
- `tests/acceptance/test_f71_proxmox_update.py` (five skip markers and the then unused
  `import pytest` removed)
- `factory/backlog/acceptance.toml` (AT-072 enabled)
- `factory/decisions.md` (one entry)

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` | PASS 3/3: ruff check clean, 278 files formatted; mypy no issues in 272 files; pytest 2048 passed, 27 skipped, 12 deselected |

The skips shown in the output are contract tests (`MEALIE_TEST_URL` unset); the rest of the skip
list was not shown. A focused `uv run pytest` of `test_f71_proxmox_update.py` and
`test_f70_proxmox_install.py` gave 14 passed and no skips, so `shellcheck` ran on
`ct/mealie-manager.sh`.

`shellcheck` was **not** run on `tests/ci/proxmox-install.sh`: no test covers it and the session
refused a direct call. Its syntax is checked with `bash -n` by `test_f72_proxmox_ci_job.py`.

## Acceptance Tests Enabled

- AT-072 (`tests/acceptance/test_f71_proxmox_update.py`, 5 tests)

## Assumptions and Follow-ups

- If the `proxmox-install` job stops with exit 114 or 113, the shared resource checks tripped on the
  runner (disk over 80% full, or too little RAM or CPU). Fix it in the CI job, not the product
  script.
- The job clones `community-scripts/core` `main`, so it may differ from the copy read here.
- The build steps are now in both `install/mealie-manager-install.sh` and `mm_build_release`; a
  change to one needs the other.
- `README.md` is T082.

## Standards Additions

None.
