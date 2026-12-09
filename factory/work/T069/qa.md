# QA Review — T069: Install and upgrade on Proxmox VE with one script

Task: T069
Run: RUN-2026-12-09-T069-QA

## Verdict

Pass With Minor Issues

No blocking issue. `factory/validate all` reproduced: lint, typecheck and test PASS (1968 passed, 24 skipped contract tests, 12 deselected). Script git mode is `100755` (`git ls-files -s`). No real Proxmox run was possible; criteria that depend on one (5, 7, 9 real-run paths) were checked by reading only, as the plan and ADR-026 allow.

## Acceptance Criteria Review

1. bash -n and shellcheck clean: met. Both tests in `test_f61_proxmox_lxc.py` run (skip markers removed) and pass.
2. `--help` to stdout exit 0, unknown option usage to stderr exit 2: met (script L78-117, `usage_error` L52).
3. Defaults: met (L7-21, ctid 100 in a dry run L165, tz fallback L174-177).
4. Usage errors before machine checks: met. Missing value incl. `--update --dry-run` (L91), static ip without gateway prints the exact text (L137), checks sit before the host checks (L145).
5. Host/ctid/update-target checks in order, exact messages: met by reading (L145-163, L396-411). `Container <ID> has no Mealie Manager install to update.` is used for a missing container and a missing `/opt/mealie-manager`.
6. Create steps 1-9 and update steps: met; the printed command lines match the plan.
7. 60 s network and health waits, failure text, success line: met by reading (`poll` L255, `health_check` L279). The failure message, `journalctl -u mealie-manager -n 50` and exit 1 are present.
8. uv version and ExecStart come from the Dockerfile: met (`read_dockerfile` L193); no version number in the script.
9. Key never printed or passed as an argument: met. It is written by builtins in a `umask 077` subshell (L338-342), pushed, then removed from the host (L346) and the container `/tmp` (L350). A dry run prints `<generated>`.
10. Update order and exclusions: met. Archive and push come first, then clear except `python/`, extract, sync, chown and restart. The unit, env file and data are not written. The port is read from the installed unit.
11. Dirty-tree notice and no files in a dry run: met (`report_tree` L244; the dry-run workdir is only a name).
12. Shebang, `set -euo pipefail`, bash 3.2 constructs, mode 100755: met.
13. The build record states no real Proxmox run and a by-reading review: met.
14. `factory/validate all`: reproduced, PASS.

## Correctness Pass Findings

1. install_source has no rollback (~L303): confirmed as a limitation, non-blocking (Medium). A failed extract or `uv sync` after the clear leaves the old code removed and the service not restarted. The running process stays up on its already-loaded code, and re-running `--update` repairs it. The plan records "update replaces the tree except python/", and AC10 fixes the order. This is a robustness improvement, not an acceptance break.
2. Update does not rewrite the unit, env file or uv (~L413): spec question, non-blocking. AC10 explicitly says update writes neither the env file nor the unit, and the plan does not call for a uv re-install. The Dockerfile-as-source rule is met for create. Logged in the decision log. Follow-up candidate: re-render the unit and re-install uv on update.
3. uv installer run as root without a checksum (~L387): rejected as a defect, noted Low. The URL is pinned to the Dockerfile's version and fetched over HTTPS from the vendor, which is the documented install method. A recorded plan decision covers the download-then-run form.
4. Numeric options only digit-checked (~L128): confirmed, Low, non-blocking. `--port 0/80/99999`, `--ctid 5` and leading zeros pass. Edge input outside normal use. A port below 1024 would fail the health check with a clear message and the log tail.
5. Create has no cleanup or resume (~L368): confirmed, Low, non-blocking. A re-run with the same ctid prints "already exists", and the user can run `pct destroy` or pick another ctid. The PRD asks for no resume.
6. `--gateway` ignored with dhcp, and no format check on a static ip or gateway (~L136): spec question, non-blocking. Ignoring the gateway is a recorded plan decision. Proxmox rejects a malformed address at `pct create`, before anything else is installed.

## Issues

Blocking: none.

Non-blocking:

- Medium: update has no stage-and-swap or rollback (finding 1). It does not block because the failure is recoverable by re-running update, and the plan fixes this behaviour.
- Medium (spec question): update leaves the unit's ExecStart and the container's uv as installed (finding 2). It does not block because AC10 requires that. A later Dockerfile CMD change or uv bump needs a new create or a manual edit.
- Low: numeric ranges are not validated (finding 4).
- Low: create leaves a partial container on failure (finding 5).
- Low: the key file stays in the container `/tmp` if `install` fails after the push (already stated in the build record). The file is mode 600 inside an unprivileged container.

## Test Coverage Review

- Acceptance: all 11 tests in `tests/acceptance/test_f61_proxmox_lxc.py` are enabled with the skip markers removed and assertions unchanged, which I confirmed by the diff stat (15 lines removed, none added). Shellcheck runs and does not skip. 13 tests pass in that file.
- Integration: `tests/integration/test_proxmox_usage.py` adds usage-error cases (`--update --dry-run`, missing value, non-numeric cores, `--update` with create options, bad `--ip`), each expecting exit 2.
- The tests use the existing `FakeHost` and `deploy_helpers`; none defines its own stand-in of an internal interface.
- The real-run paths (checks, waits, clean-up) are untested by design (ADR-026).
- `factory/backlog/acceptance.toml` marks AT-062 enabled. No `.github/` change.

## Follow-ups

Candidate task: harden Proxmox update. Re-render the unit and re-install the pinned uv on `--update`, stage and swap the source tree so a failed extract or sync leaves the old code, and range-check `--port` (1024-65535) and `--ctid` (>=100). Run the script on a real Proxmox host once.
