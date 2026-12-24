# QA Review — T080: Install on Proxmox with one command

Task: T080
Run: RUN-2026-12-24-T080-QA
Date: 2026-12-24
Base: 698642aad4c049038085f0f53af7181916b0e3fa
Reviewed commit: 7af3bba

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` passes (3/3; 2043 passed, 32 skipped, 12 deselected).
The `proxmox-install` job has never run, and the installer is not confirmed on real Proxmox.

## Acceptance Criteria Review

| # | Criterion (plan) | Result | Evidence |
|---|---|---|---|
| 1 | Both scripts exist, mode 100755, pass `bash -n` and `shellcheck`, no `8000`; `deploy/proxmox/` gone | Met | `git ls-files -s` shows 100755 for both and no `deploy/proxmox` entry; `test_f70_the_old_script_is_gone_and_both_new_scripts_are_clean` |
| 2 | ct defaults, one marked block, closing URL on 6325, failed build prints no URL | Met | `ct/mealie-manager.sh` read against the plan; four `test_f70` ct tests run it against `FakeBuildFunc` |
| 3 | `update_script` says not supported, exits non-zero, changes nothing | Met | Read: `header_info`, `msg_error`, `exit 1`. No test runs it (by design) |
| 4 | Latest release tarball, uv version from its `Dockerfile`, service user, data folder, private env file, hardened unit, 60 s health wait | Met on reading | Script matches ADR-028 steps 1 to 9; three `test_f70` text tests. Runtime behaviour is unproved until CI runs |
| 5 | No shared function copied or redefined, no test hook, narrow `shellcheck` directives with a reason | Met | Two directives, each above one line with a reason; `test_f72_the_shim_replaces_only_the_release_lookup_and_download` |
| 6 | `proxmox-install` job beside `validate` and `docker`, with the listed checks | Met on reading | `ci.yml` read in full; `git log --stat` shows 9 lines added and none removed; triggers unchanged, nothing published or filtered, no secrets. `tests/ci/proxmox-install.sh` has every listed check. The job was not run |
| 7 | No pytest test runs the install script or reaches network, Docker or Proxmox | Met | `test_f70` and `test_f72` read: text checks, `bash -n`, and the ct script against the fake only |
| 8 | `factory/validate all` passes | Met | Reproduced in this run |
| 9 | Task record says not confirmed on Proxmox and that the job is proved only in GitHub CI | Met | `build.md`, Summary |

Task criteria: AT-071 and AT-073 are enabled (`acceptance.toml`) and pass. The only changes to the two
test files are removed skip markers and the unused `import pytest`. The deleted AT-062 and AT-068
files are already marked superseded by AT-071. `test_proxmox_usage.py`, the `FakeHost` stubs and the
one `pct` assertion are removed as the task's scope says.

Screens: the task names no mockup; no UI change.

Static check of the CI path against the upstream copy in `factory/increments/13/upstream/core`:
`tools.func` sources `forge.func` before the appended shim, so the three overrides win; the tarball
URL ends in `v0.1.0.tar.gz` as the shim expects; `setting_up_container` creates `/etc/timezone` from
`tz` when the Debian 13 image has none; `network_check` accepts TCP when ping is filtered. No
obvious failure found. This is not a substitute for running the job.

Checks not run:

- The `proxmox-install` job (needs Docker and the network). Its runtime part of criteria 4 and 6 is
  unproved; read its log on the pull request.
- `shellcheck` on `tests/ci/proxmox-install.sh`. No acceptance criterion depends on it (criterion 1
  covers the two product scripts).
- Real Proxmox.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `tests/ci/proxmox-install.sh:10`: the job can pass while installing the published release | Confirmed as a latent weakness, non-blocking (Medium). See Issue 1 |
| 2 | `README.md:125`: README still names `create-lxc.sh` | Accurate, deferred by the task's scope to T082. Non-blocking spec question, recorded in the decision log. See Issue 3 |
| 3 | `install/mealie-manager-install.sh:87`: no service logs on health timeout | Confirmed, non-blocking (Low). See Issue 2 |

## Issues

Blocking: none.

Non-blocking:

1. **Medium** — `tests/ci/proxmox-install.sh:10`, `tests/ci/fake-release.func`. The fake release is
   `0.1.0`, the same as the existing tag `v0.1.0`, and only the version proves what was installed. If
   upstream stops calling `_download_source_tarball` (or both it and the lookup), the real `v0.1.0`
   would be downloaded once the repository is public with that release. That tag has a uv version in
   its `Dockerfile` and reports its version on `/healthz`, so the job would stay green.
   Not blocking: with the upstream code as read, the overrides take effect and the commit under test
   is installed. It needs a later upstream change. Fix: use a version no release can have (for
   example `999.0.0`) and check the shim was used.
2. **Low** — `install/mealie-manager-install.sh:86-89`. On health timeout the script only points to
   `journalctl`, where the old script printed the last 50 lines. If the host then removes the failed
   container, the log goes with it. Not blocking: the install fails correctly with the message the
   plan specifies. Fix: print `journalctl -u mealie-manager -n 50 --no-pager || true` before `exit 1`.
3. **Low (spec question)** — `README.md:125-157` documents a deleted script, including `--update`,
   and the new `update_script` only refuses. Not blocking: the task puts the README out of scope
   (T082) and T081 writes the update. Both should land before the next release.

### Follow-ups

Candidate follow-up task (could be folded into T081, which extends the same CI script):

- Make the CI fake release impossible to confuse with a real one, and fail if the shim was not used
  (Issue 1).
- Print the service log when the health wait times out (Issue 2).

## Test Coverage Review

| Criterion | Test that fails without the change |
|---|---|
| 1, 2 | `test_f70_proxmox_install.py`: the old-script, default-container, URL, failed-install and marked-block tests |
| 3 | None; checked by reading (no test may run `update_script`) |
| 4 | Text checks in `test_f70`; behaviour only in the `proxmox-install` job |
| 5 | `test_f70_shared_functions_are_loaded_and_not_copied`, `test_f72` shim test |
| 6 | `test_f72` job and script tests (presence and text only) |
| 7, 9 | Review |
| 8 | `factory/validate all` |

No new or changed acceptance test defines its own stand-in of an internal interface. The `test_f72`
checks are text checks, so the CI job's first real run is the only behavioural proof.
