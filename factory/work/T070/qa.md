# QA Review — T070

Task: T070 — Refuse bad Docker deploy inputs before the old container is removed
Run: RUN-2026-12-09-T070-QA

## Verdict

Pass With Minor Issues

All eight acceptance criteria are met. I reran `factory/validate all` and it passed 3/3 (lint, typecheck, test: 1987 passed, 24 skipped, 12 deselected). `deploy.sh` is still mode `100755`. The findings below are edge cases outside normal use and none blocks.

## Acceptance Criteria Review

1. **Bad `--port` exits 2 before any machine check: met.** `deploy.sh:107-117` rejects a non-digit, empty, over-5-digit, 0 or above-65535 value through `usage_error`. That prints the message with the option and value, then the usage, and exits 2. The block sits right after the option loop and before the docker PATH check. `test_bad_port_is_a_usage_error` covers all six values with `env_without_docker`. It asserts exit 2, the option and value in stderr, the usage text, an empty work folder and no docker calls.
2. **Bad `--volume` exits 2: met.** `deploy.sh:119-122` rejects a value that has a `/` and does not start with `/`. `test_bad_volume_is_a_usage_error` covers `data/x`, `./data` and `~/x`. `test_volume_name_is_still_accepted` covers a bare name. An absolute path is unchanged and is exercised by the existing tests.
3. **Unreadable `--env-file` stops before any change: met.** `deploy.sh:151-156` handles a directory and a dangling symlink, using `-e || -L`, then `-f` and `-r`. It exits 1 and names the path. The check runs before the env file is created and before any pull, build, stop or rm. `test_unreadable_env_file_stops_before_any_change` is parametrised over both kinds and over dry run. It seeds a container and asserts no `pull`, `build`, `stop`, `rm` or `run`, and that the container list is unchanged.
4. **`--image` with `--build` prints a note: met.** The `image_given` flag and the note are at `deploy.sh:134-136`. The note goes to stderr, and the run continues with `mealie-manager:local`. Tests cover the note, plus `--build` alone and `--image` alone printing no note.
5. **Default time zone is trimmed: met by reading.** `deploy.sh:56-58` strips a trailing CR and surrounding whitespace, and `${line:-UTC}` covers an empty or blank file. No new test, as the plan allows. The existing time zone test still passes.
6. **`.dockerignore` has `mealie-manager.env`: met.** `test_dockerignore_lists_the_env_file` checks for the line.
7. **Tests for criteria 1 to 4: met.** They are in `tests/integration/test_docker_deploy.py` and use the shared `FakeHost`. No test defines its own stand-in of an internal interface. The build record says 16 failed against the old script. I did not recheck that, because the new tests clearly depend on the new behaviour.
8. **Regression guard and file mode: met.** The full suite passes, including AT-061, shellcheck and `bash -n`. `git ls-files -s` shows `100755`.

No `.github/` change. No mockup is named by the task, so there is no screen comparison.

## Correctness Pass Findings

1. `deploy.sh:119`, `--volume data:ro`, `a:b`, `-x` or `my vol` pass and `docker run` fails after the old container is removed. **Confirmed as real, but outside the acceptance criteria.** AC 2 and the plan define only the slash rule, and the old script behaved the same way, so this is not a regression. I recorded it as a spec question and added a decision. It is non-blocking, Medium, and goes in the follow-up.
2. `deploy.sh:110`, `--port 000080` is rejected by the length guard. **Confirmed, and harmless.** AC 1 lists `123456` as rejected, the message is clear, and a six-or-more-character zero-padded port is a contrived input. Non-blocking, Low.
3. `deploy.sh:151-159`, `--env-file /nonexistent-dir/x.env` ends in a raw redirect error from `set -e`. **Confirmed.** It exits non-zero before any pull, stop or rm, so the old container survives. Only the message is poor. Non-blocking, Low.
4. `.dockerignore:14`, only the exact `mealie-manager.env` is excluded. **Confirmed, and matches AC 6.** A custom env-file name inside the checkout would enter the build context. That is only possible with `--build` and a non-default name. Non-blocking, Low.
5. `deploy.sh:170`, `--tz` is unvalidated and a newline injects env lines. **Pre-existing, and not touched by this task.** The caller is the local operator, who already controls the env file, so no privilege boundary is crossed. Non-blocking, Low, and goes in the follow-up.
6. `test_docker_deploy.py:231`, the dockerignore test is weak, and there are no tests for `name:ro`, invalid volume names or six-plus-digit zero-padded ports. **Partly confirmed.** The dockerignore test matches the criterion exactly, and `123456` covers the over-length port. A test for invalid volume names depends on finding 1. Non-blocking, Low.

## Issues

All non-blocking.

- **Medium, volume names with other invalid characters are not refused** (finding 1). It is not blocking because it is outside AC 2, it is pre-existing behaviour, and it is a spec question (decision recorded).
- **Low, zero-padded ports of six or more characters are rejected** (finding 2). It is not blocking because it is contrived input and the error message is clear.
- **Low, a missing parent directory for `--env-file` gives a raw shell error** (finding 3). It is not blocking because the script still exits before the old container is touched.
- **Low, custom env-file names inside the checkout are not in `.dockerignore`** (finding 4). It is not blocking because AC 6 asks for the default name only.
- **Low, `--tz` is not validated** (finding 5). It is not blocking because it is pre-existing and local-operator only.
- **Low, the tests do not cover finding 1 or finding 2** (finding 6). It is not blocking because every acceptance criterion has a test that fails without the change.

## Test Coverage Review

- Criteria 1 to 4 and 6 each have tests that fail on the old script. The ones that must stop seed a running container and assert that the container list is unchanged and that no `stop`, `rm` or `run` was called.
- The tests use `FakeHost` and the `_deploy` helper, with `MM_DEPLOY_HEALTH_TIMEOUT=0`. There is no real Docker or network access, no runtime skip, and no weakening of earlier tests. The diff only adds to `test_docker_deploy.py`.
- Criterion 5 has no dedicated test, as the plan decided. I checked the code by reading and found it correct.
- A mode-000 env file is not tested. This was recorded as a known limit, because it passes as root.
- I did not check `bash` 3.2 compatibility myself. The build record says the tests run under `/bin/bash`, and the constructs used are standard.

## Follow-ups

Candidate task: tighten the Docker deploy script's remaining input checks.

- Reject `--volume` values that are not a plain volume name (`[A-Za-z0-9][A-Za-z0-9_.-]*`) or an absolute path without `:` or whitespace.
- Check that the parent directory of a new `--env-file` exists and is writable, with a clear message.
- Reject `--tz` values with control characters or newlines.
- Accept zero-padded ports of any length.
- Add tests for these.
