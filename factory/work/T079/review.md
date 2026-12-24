# QA Review — T079: Make 6325 the default port

Task: T079
Run: RUN-2026-12-24-T079-QA
Date: 2026-12-24

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all pass (2056 passed, 44 skipped, 12 deselected). No blocking issues. One accepted risk needs action at release time: `deploy.sh` does not work with images from before this change (finding 1).

## Acceptance Criteria Review

Task criteria:

- AT-070 is enabled and passes: met. The diff of `test_f69_default_port.py` deletes the six skip markers and nothing else (the plan says five, a miscount). `acceptance.toml` has `enabled = true`.
- No use of port 8000 in the `Dockerfile`, `docker-compose.yml`, `ci.yml` or `deploy/docker/`: met. A `git grep` for `8000` finds none there.
- Only the superseded tests are removed: met. The diff removes `_run_line`, the two F60 port tests and the now unused `import stat`, and the one F66 test. The remaining tests in both files are untouched and pass. The registry marks AT-061 and AT-067 as superseded by AT-070.
- `factory/validate all` passes: met, reproduced.

Plan criteria:

- `Dockerfile` `EXPOSE`, `HEALTHCHECK` and `CMD` use 6325: met in the text. The running image was not checked here (see Test Coverage Review).
- Compose maps `6325:6325`, and Mealie stays at `9925:9000`: met.
- `ci.yml`: met. Only the mapping and the curl URL in the `docker` job change, and the task needs both. No job, step, trigger or secret is touched, so CI is not weakened.
- `deploy.sh`: met. The default host port, the container side of `-p` and the help text say 6325. The health and printed URLs come from `$port`. `--port 9000` gives `-p 9000:6325`.
- README: met. Outside "Proxmox VE LXC", `8000` is on line 101 only, in "Docker host", with `--port 8000`. Line 139 is in the Proxmox subsection, which is out of scope.

PRD 013 also says no 8000 remains in `deploy/`. `deploy/proxmox/create-lxc.sh` still has it, as the task's scope says; T080 deletes that script.

Design and standards: a literal replacement as planned, with no app code, port variable or fallback.

## Correctness Pass Findings

1. `deploy/docker/deploy.sh:205`, images that listen on 8000. The behaviour is confirmed, and it is a spec question, not a defect to send back.
   - `git show v0.1.0:Dockerfile` starts uvicorn on 8000. The script removes the old container before it starts the new one, so the described failure follows from the code: health check timeout, exit 1, app unreachable. It was not run against real Docker. `--port` does not help, because it sets only the host side.
   - The acceptance does cover this case. PRD 013 fixes the `-p PORT:6325` line and allows no fallback for 8000. ADR-028 on its own is general, but the plan's Risks section and its entry in the decision log name this case, including pinned older tags.
   - The data volume and env file are not touched. Resolution added to the decision log.
2. `README.md:201`, the version check uses 6325 while the Proxmox script uses 8000. Confirmed as a non-blocking Low. It is a temporary mismatch inside increment 13, listed in the plan's Risks. PRD 013 says the old script was never used. T080 and T082 end it.
3. `README.md:101`, no upgrade note for Compose or `docker run` users. The fact is right, and it is a spec question. PRD 013 (Compatibility) asks for one line in "Docker host", and the pending AT-074 test allows `8000` on one README line only. "Before this change" is close to the PRD's own wording. Resolution added to the decision log.

## Issues

No blocking issues.

Non-blocking:

- Medium: `deploy.sh` run with an image from before this change replaces a working container with an unreachable one (finding 1). It doesn't block because the PRD and a recorded plan decision accept it. It affects the default `latest` until a release includes this change, and older pinned tags after that.
- Low: the README does not tell users that `deploy.sh` now needs an image from this change or later (finding 1). It doesn't block because no criterion asks for it.
- Low: the README's version check does not match the old Proxmox script's port (finding 2). It doesn't block because T080 and T082 remove the mismatch.
- Low: Compose and `docker run` users get no upgrade note of their own (finding 3). It doesn't block because the README does what the PRD asks.

## Test Coverage Review

- `Dockerfile`, Compose, `ci.yml` and `deploy.sh` each have an AT-070 assertion on 6325 that fails on the old port. `test_packaging.py` and `test_docker_deploy.py` cover `EXPOSE`, the health check message and `-p 80:6325`.
- The replacement tests keep every other assertion of the three removed tests: command order, env file mode, key length, `TZ`, and the versioned build.
- The fakes rule (D-044) is met: the tests use the shared `FakeHost` and define no stand-ins.
- Weak spots: the `deploy.sh` help text is not asserted on 6325 (checked by reading), and only one README address is asserted (the rest checked by search).
- Could not be run: building and starting the image, because QA may not run Docker. This leaves the PRD example "The image's health check passes with the app listening on 6325" unproved here. The CI `docker` job curls `/healthz` on 6325, but does not check Docker's own `HEALTHCHECK` status. Its result for this commit was not seen.
- 44 tests are skipped, including the contract tests, which need `MEALIE_TEST_URL`. No criterion of this task depends on the contract tests.

## Follow-ups

Release step for the maintainer: publish a release that includes this change before running `deploy.sh` with the default image on an existing host. Until then, `--build` works.

Candidate task: make the port change safer for people who upgrade.

- Say in "Docker host" that the script needs an image from this change or later, without naming the old port number, so AT-074 still passes.
- Consider having `deploy.sh` check the image's exposed port after the pull and stop before it removes the old container. This would need a new decision, because the current one rules out a check.
- Assert the `--port` help text in a test.
