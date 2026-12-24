# QA Review — T081: Update the container, falling back if it fails

Task: T081
Run: RUN-2026-12-24-T081-QA
Base commit: eb66a4048f8d941b1e65d3ca8cf2a1d3f755e697

## Verdict

Pass With Minor Issues

No blocking defect was found. **The update code has not been executed by anyone.** The behaviour in
criteria 2, 3, 4 and 8 was checked by reading `ct/mealie-manager.sh`, `tests/ci/proxmox-install.sh`
and the shared functions in `factory/increments/13/upstream/core`. The `proxmox-install` CI job is
the only run of it, and its log has not been seen.

Checks run: `factory/validate all` PASS 3/3 (ruff clean; mypy clean, 272 files; pytest 2048 passed,
27 skipped, 12 deselected).

Checks not run:
- `tests/ci/proxmox-install.sh` (needs Docker and the network). Criteria 2, 3, 4 and 8 depend on it.
- `shellcheck` on `tests/ci/proxmox-install.sh`.
- No screens check: the task has no UI.

No file under `.github/` changed. `factory/packs/` does not exist.

## Acceptance Criteria Review

| # | Criterion (plan) | Result | Evidence |
|---|---|---|---|
| 1 | AT-072 enabled and passes | Met | The diff removes the five skip markers and the then unused `import pytest` (in the decision log); no assertion changed. `validate all` passes. |
| 2 | Up to date: message, no restart, nothing changed | Met by reading; CI not run | `ct/mealie-manager.sh:159-161`: status 1 exits 0 before any stop or write. A successful update removes `.pending` (:205), so the next check is not treated as unfinished. CI `check_update_again` compares `MainPID` and start time. |
| 3 | Newer release: stop, back up, deploy, build, start, healthy, no leftovers | Met by reading; CI not run | `mm_backup` (:82-95), `mm_deploy_release` (:67-78), commit at :203-206. Build steps match `install/mealie-manager-install.sh:23-39`. CI scenario 1. |
| 4 | Failed download, build or start restores and reports | Met by reading; CI not run (build and start only) | The subshell (:183-192) turns a failure or `exit` into a status; :194-199 restores and reports. A download failure returns 250 in `fetch_and_deploy_release` and takes the same path. `mm_restore_previous` covers database, version file, program, `reset-failed` and health. Messages match the plan (:129, :131). |
| 5 | Interrupted update restored first | Met by reading; no test | :141-151, before the installation and release checks. The shared resource checks run earlier, as the plan orders. |
| 6 | Env file and unit never written | Met | Neither path appears in the script (AT-072 `never_touches`); CI compares checksums. |
| 7 | Failed release check changes nothing, exits non-zero | Met by reading; no test | :159-164. `check_for_release` returns non-zero statuses other than 1 on failure, and nothing has been changed by then. |
| 8 | `proxmox-install` runs four scenarios, checks version and data | Scenarios present; **job not run** | `tests/ci/proxmox-install.sh:258-315`. Revision ids match the file numbers, so `break_start` chains onto the current head, and migrations run inside `create_app` before the injected raise. |
| 9 | No pytest runs `update_script`; `validate all` passes | Met | AT-072 reads text only; `validate all` PASS. |

## Correctness Pass Findings

1. **:141, restore after an interrupted update can discard newer data.** Confirmed by reading.
   It contradicts criterion 5 and ADR-028 step 2, which require the restore, so it is a spec
   question. Decision recorded. Issue 1.
2. **:138, resource checks run before the restore.** Confirmed: `check_container_storage` exits 114
   unattended above 80% and `check_container_resources` exits 113. ADR-028 and the plan order them
   first, so it is a spec question. Decision recorded. Issue 2.
3. **:185, SIGHUP kills the deploy.** Rejected as described. The first `$STD` external command in
   the subshell goes through `_cs_shield_hangup` (`core.func:1037-1051`), which runs `trap '' HUP` in
   the deploy subshell itself, so `uv sync`, the start and the health wait ignore a dropped console.
   A hang-up before that first command would end the subshell, and the result is a restore of the
   old version, which is safe. Read from the shared code, not run.
4. **:183, Ctrl-C mid-update exits with no rollback.** Confirmed. The plan lists it as a known risk,
   and it is not a failed download, build or start. The next `update` restores. Issue 3.
5. **:85, the old backup is removed before the new copy succeeds.** Confirmed. ADR-028 step 4
   requires that order and the live database is untouched, so it is a spec question. Decision
   recorded. Issue 4.
6. **:131, "run update again" advice.** Partly confirmed. When the old program is already back and
   only its start or health check failed, rerunning retries the new release. That takes a fresh
   backup and restores again on failure, so it does no harm, but it does not repair the old one. The
   wording is the plan's own. Issue 5.

## Issues

No blocking issues.

Non-blocking:

1. **Medium (spec question).** `ct/mealie-manager.sh:141`: if an update is cut off during the health
   wait, the enabled service can come up on the new release after a reboot and take data; the next
   `update` replaces that data with the pre-update backup, and the warning does not say so. Not
   blocking: criterion 5 requires it, and it needs an interruption in a window of about 60 seconds.
2. **Low (spec question).** :138-139: an unattended update on a full or under-provisioned container
   stops before restoring an interrupted one, leaving the service down. Not blocking: the order is
   the plan's, and an interactive run can continue.
3. **Low.** :183-188: Ctrl-C or SIGTERM mid-update leaves the service stopped, or the new release
   unconfirmed, until `update` is run again. Not blocking: a known plan risk outside the failure
   cases in criterion 4.
4. **Low (spec question).** :85: a failed copy leaves no database backup. Not blocking: ADR-028
   orders it, and nothing live is lost.
5. **Low.** :131: the advice does not help when the old release itself will not start; the journal
   pointer in the same message does. Not blocking: the plan's wording, and no harm from following it.
6. **Low.** No test covers the interrupted-update restore (criterion 5), a failed release check
   (criterion 7), a failed download or the "is not running" message. Not blocking: the plan's test
   plan proves these by reading, and no pytest may run `update_script`.

## Test Coverage Review

- AT-072 (5 tests) checks the script's text. It would fail without the change, but says nothing
  about behaviour.
- The four CI scenarios are the behavioural coverage for criteria 2, 3, 4 (build and start) and 8.
  They check health and version, the service user, data markers, the recorded version, env and unit
  checksums and leftover files. The migration scenario also checks that the new release reached
  start-up and that its table is gone afterwards. They have not run.
- Criteria 5 and 7 have no test.
- Watch on the first CI run: exit 114 or 113 from the shared resource checks would mean the runner's
  disk or size, to be fixed in the job and not in the product script.

## Follow-ups

One candidate task, **harden the update against interruption**:
- Restore, or at least say what to do, on INT and TERM during an update (issue 3).
- Say in the interrupted-update warning, and in the README (T082), that data entered since the
  interrupted update is replaced (issue 1).
- Add CI scenarios for an interrupted update and a failed download (issue 6).
