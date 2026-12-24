# Build Record — T080: Install on Proxmox with one command

Task: T080
Run: RUN-2026-12-24-T080-BUILD
Date: 2026-12-24

## Summary

`ct/mealie-manager.sh` and `install/mealie-manager-install.sh` replace
`deploy/proxmox/create-lxc.sh`, and `ci.yml` has a new `proxmox-install` job that runs the install
script in a Debian 13 container with systemd.

**The installer is not yet confirmed on real Proxmox.** Container creation, the menus, the real
release lookup and the hardened unit in an unprivileged LXC are unproved until the maintainer runs
it there. The `proxmox-install` job can only be proved in GitHub CI: it has **not been run**, so its
first run is on the pull request. Read its log there before calling the task done.

`update_script` only says updating is not supported yet and exits 1 (T081 writes the real one). No
test runs it; it was checked by reading it.

CI change: one job added, `proxmox-install` (checkout, then `bash tests/ci/proxmox-install.sh`),
to prove the install script. `validate`, `docker` and the triggers are unchanged, and nothing is
published.

## Files Changed

- `ct/mealie-manager.sh` (new, `100755`)
- `install/mealie-manager-install.sh` (new, `100755`)
- `tests/ci/proxmox-install.sh` (new, `100755`), `tests/ci/fake-release.func` (new)
- `.github/workflows/ci.yml` (the `proxmox-install` job)
- `deploy/proxmox/create-lxc.sh` (deleted)
- `tests/acceptance/test_f61_proxmox_lxc.py`, `tests/acceptance/test_f67_proxmox_version.py`,
  `tests/integration/test_proxmox_usage.py` (deleted)
- `tests/fakes/fake_host.py`, `tests/integration/test_fake_host.py` (the `pct`, `pveam`, `pvesh`
  stubs removed; test renamed to `test_lookups_answer`)
- `tests/acceptance/test_f70_proxmox_install.py`, `tests/acceptance/test_f72_proxmox_ci_job.py`
  (skip markers and the then unused `import pytest` removed)
- `factory/backlog/acceptance.toml`, `factory/decisions.md`

## Validation Evidence

| Command | Result |
|---|---|
| `factory/validate all` (first run) | FAIL: lint (unused `import pytest` in the two acceptance files); typecheck PASS; test 2042 passed, 1 failed (`shellcheck` SC1091 on the install script), 32 skipped, 12 deselected |
| `factory/validate all` (second run, on the committed code) | PASS 3/3: lint clean, 278 files formatted; mypy no issues in 272 files; test 2043 passed, 32 skipped, 12 deselected |

The skips are the contract tests (`MEALIE_TEST_URL` unset) and the pending acceptance tests of T081
and T082.

`shellcheck` runs on the two product scripts inside the tests. It was not run on
`tests/ci/proxmox-install.sh` (the session refused a direct `shellcheck` call); that script is only
checked with `bash -n`.

## Acceptance Tests Enabled

- AT-071 (`tests/acceptance/test_f70_proxmox_install.py`, 9 tests)
- AT-073 (`tests/acceptance/test_f72_proxmox_ci_job.py`, 3 tests)

## Assumptions and Follow-ups

- The shared function names and behaviour were checked against the copy of `community-scripts/core`
  in `factory/increments/13/upstream/`. The CI job clones `main`, so an upstream change can break it
  (accepted in ADR-028).
- `README.md` still names `create-lxc.sh` until T082.
- The one-line command returns 404 until the repository is public and has a release.

## Standards Additions

None.
