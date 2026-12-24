# T081 notes

- Build: `e9aad49`, `factory/validate all` passed. QA: Pass With Minor Issues (`qa.md`).
- Correctness pass: 6 findings. QA confirmed 1, 2, 4 and 5 (non-blocking; 1, 2 and 5 are spec
  questions), partly confirmed 6 (non-blocking) and rejected 3 (SIGHUP).
- Not verified: `update_script` has never been executed. Only the `proxmox-install` CI job runs it,
  and that job had not run as of T080. If CI fails, exit 113 or 114 means the shared resource or
  disk check tripped on the runner: fix the CI job, not the product script.
- No test covers the interrupted-update restore, a failed release check or download, or the
  "is not running" message. `shellcheck` was not run on `tests/ci/proxmox-install.sh`.
- `review.md` is a duplicate of `qa.md`: the orchestrator gave QA the wrong path. `qa.md` counts.
- CI fix `57ab382` (disk and resource checks stubbed in the CI test only). QA round 2: Pass With
  Minor Issues. Correctness pass 2: 5 findings, all confirmed, none blocking.
- Still unrun: everything in the update past the disk check. By reading, the later CI scenarios can
  pass, but CI clones upstream `main`. A further CI failure is the first real test of that code.

## Follow-ups

- Harden the update against interruption: restore (or say what to do) on INT and TERM; warn, also
  in the README (T082), that data entered since an interrupted update is replaced; add CI scenarios
  for an interrupted update and a failed download. Keep a copy of the live database before
  restoring an interrupted update, and make the build-failure CI scenario assert a build-specific
  line.
