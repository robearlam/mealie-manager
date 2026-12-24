# QA Review — T081: Update the container, falling back if it fails

Task: T081
Run: RUN-2026-12-24-T081-QA-2
Base commit: eb66a4048f8d941b1e65d3ca8cf2a1d3f755e697
Reviewed at: 57ab382 (second round, full re-review)

## Verdict

Pass With Minor Issues

No blocking defect was found. **The update itself has still never run.** In the one CI run so far
(`factory/work/T081/ci-failure.log`) the install, health, service, file, key and restart checks
passed, then the first update stopped in the shared `check_container_storage` at 83% disk use. No
line of `update_script` after `ct/mealie-manager.sh:138` has been executed. Criteria 2, 3, 4 and 8
rest on reading until the `proxmox-install` job passes, so that job must be green before the merge.

Checks run: `factory/validate all` PASS 3/3 (ruff clean; mypy clean, 272 files; pytest 2048 passed,
27 skipped, 12 deselected).

Checks not run:
- `tests/ci/proxmox-install.sh` (needs Docker and the network). Criteria 2, 3, 4 and 8 depend on it.
- `shellcheck` on `tests/ci/proxmox-install.sh`.
- No screens check: the task has no UI.

No file under `.github/` changed. `factory/packs/` does not exist.

**Does the CI fix (57ab382) weaken the job?** No. It changes only `tests/ci/proxmox-install.sh`; no
scenario or assertion was removed or loosened. The `df` stand-in (:100-112) answers only the exact
arguments `/ -P`, which the shared storage check uses, and passes every other call to
`/usr/bin/df`. `var_cpu=1 var_ram=1` (:229) lowers the limits of the shared resource check. Both
checks still run, but the job cannot show how they refuse, which it never asserted. The product
script gained no test hook. The change from the plan's suggestion (freeing runner disk) is in the
decision log.

**Can the later scenarios pass?** By reading, yes; nothing was found that must fail. This was read
from the local copy of the shared functions, while CI clones their current `main`, which may differ.
- Newer release: the shim supplies 999.0.1. The old folder is moved away, so `setup_uv` keeps uv and
  installs Python again under `/opt/mealie-manager/python`. `.pending` is removed at :205.
- Again: the shared check returns 1 for "No update available", and the script exits 0 before any stop.
- Build failure: the invalid `uv.lock` should make `uv sync --locked` fail; the subshell ends
  non-zero and the restore follows. `run_update` uses `pipefail`, so `tee` does not hide the status.
- Start failure: `ci_fail` follows the current head revision, and the migration runs before the
  injected error. The 60 second wait expires, then `reset-failed` and the restore run.

## Acceptance Criteria Review

| # | Criterion (plan) | Result | Evidence |
|---|---|---|---|
| 1 | AT-072 enabled and passes | Met | Only the five skip markers and the then unused `import pytest` were removed; no assertion changed. `validate all` passes. |
| 2 | Up to date: message, no restart, nothing changed | Met by reading; CI not run | `ct/mealie-manager.sh:159-161` exits 0 before any stop or write. CI :287-294 compares PID and start time. |
| 3 | Newer release: stop, back up, deploy, build, start, healthy, no leftovers | Met by reading; CI not run | :168-208, `mm_backup` :82-95, `mm_deploy_release` :67-78. Build steps match `install/mealie-manager-install.sh`. CI :277-285. |
| 4 | Failed download, build or start restores and reports | Met by reading; CI not run (build and start only) | The subshell :183-192 turns a failure or `exit` into a status; :194-199 restores, reports and exits 1. Messages :129 and :131 match the plan. |
| 5 | Interrupted update restored first | Met by reading; no test | :141-151, before the installation and release checks. The shared capacity checks run earlier, as ADR-028 orders. |
| 6 | Env file and unit never written | Met | The script names neither path (AT-072 checks this). CI also compares checksums. |
| 7 | Failed release check changes nothing, exits non-zero | Met by reading; no test | :159-164, before any change. |
| 8 | `proxmox-install` runs four scenarios, checks version and data | Scenarios present; **update part never run** | `tests/ci/proxmox-install.sh:277-320`, with `check_updated_state` :264-275 after each. |
| 9 | No pytest runs `update_script`; `validate all` passes | Met | AT-072 reads text only; `validate all` PASS. |

## Correctness Pass Findings

1. **`ct/mealie-manager.sh:141`, data loss after an interrupted update.** Confirmed by reading. If
   the update is cut off between the start (:71) and the commit (:203), the new release can keep
   running, or come up after a reboot, and take data. The next `update`, however much later, deletes
   that database and puts the old backup back. Criterion 5 and ADR-028 step 2 require the restore, so
   it is a spec question. Decision recorded. Issue 1.
2. **:183, Ctrl-C or SIGTERM leaves the service stopped.** Confirmed, with one correction: the shared
   handlers do print that the run was interrupted, but nothing about the stopped service or running
   `update` again. Before :94 there is no `.previous` folder, so the next run does not restore or
   start anything first; if its release check fails, the service stays stopped. Issue 2.
3. **:138, capacity checks run before the restore.** Confirmed: an unattended run exits 114 above
   80% disk use, or 113 when under-provisioned. ADR-028 and the plan set this order, so it is a spec
   question. Decision recorded. Issue 3.
4. **:205, interruption between the commit and the `.pending` removal.** Confirmed: the next run
   treats the finished update as unfinished and deploys the same release again, with a backup and a
   restart. Issue 4.
5. **`tests/ci/proxmox-install.sh:302`, the build scenario does not prove a build failure.**
   Confirmed: only the general message is asserted, so a failed download would pass too. Issue 5.

## Issues

No blocking issues.

Non-blocking:

1. **Medium (spec question).** `ct/mealie-manager.sh:141`: data entered since an interrupted update
   is lost at the next `update`, and the warning does not say so. Not blocking: criterion 5 requires
   the restore, and it needs an interruption during the start and health wait (up to 60 seconds).
2. **Low.** :168-192: an interrupted update leaves the service stopped, or the new release
   unconfirmed, without advice. Not blocking: a risk the plan accepts, outside criterion 4's cases.
3. **Low (spec question).** :138-139: a full or under-provisioned container stops an unattended run
   before an interrupted update is restored. Not blocking: the recorded order, and an interactive
   run can continue.
4. **Low.** :203-205: a needless second deploy after a badly timed interruption. Not blocking: a
   very short window, and no data is lost.
5. **Low.** `tests/ci/proxmox-install.sh:302`: the build scenario does not check why the update
   failed. Not blocking: the plan specified this assertion, and the scenarios on either side use the
   same download path. Asserting `Deployed: mealie-manager (999.0.2)` as well would close it.
6. **Low (spec question).** `ct/mealie-manager.sh:85`: the old backup is deleted before the new copy
   succeeds. Not blocking: ADR-028 step 4 orders it, the live database is untouched, and it is
   already in the decision log.
7. **Low.** No test covers an interrupted update (criterion 5), a failed release check (criterion
   7), a failed download or the "is not running" message. Not blocking: the plan proves these by
   reading, and no pytest may run `update_script`.

## Test Coverage Review

- AT-072 (5 tests) checks the script's text. It would fail without the change, but proves no
  behaviour.
- The four CI scenarios are the only behavioural coverage, for criteria 2, 3, 4 (build and start)
  and 8. They check health, version, service user, data, checksums and leftover files; the start
  scenario also checks that the release got as far as starting and that its table is gone. None has
  completed yet.
- Criteria 5 and 7 have no test.

## Follow-ups

One candidate task, **harden the update against interruption**:
- Keep a copy of the live database before restoring an interrupted update, and say in the warning
  and the README (T082) that newer data is replaced (issue 1).
- On INT and TERM, restore or at least say what to do (issue 2).
- Remove `.pending` before the commit rename, if a restore still works from there (issue 4).
- Make the build scenario assert the deploy line, and add scenarios for an interrupted update and a
  failed download (issues 5 and 7).
