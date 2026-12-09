# Build Record — T070

Task: T070
Run: RUN-2026-12-09-T070-BUILD

## Summary

`deploy/docker/deploy.sh` now refuses a malformed `--port` or `--volume` (exit 2, message then usage, before any machine check) and an `--env-file` that exists but is not a readable regular file (exit 1, before any pull, build, stop or rm; also in a dry run). `--image` with `--build` prints a note to stderr. The default time zone is trimmed of whitespace and a carriage return. `.dockerignore` lists `mealie-manager.env`. The port is normalised with `10#` arithmetic, so `0080` becomes `80` in `-p` and the health URL.

Tests were written first and confirmed failing (16 failed) against the old script.

## Files Changed

- `deploy/docker/deploy.sh`: port and volume validation, env file check, `--image` note, time zone trim. Mode stays `100755`.
- `.dockerignore`: added `mealie-manager.env`.
- `tests/integration/test_docker_deploy.py`: tests for criteria 1 to 4 and 6.

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass (263 files formatted), typecheck pass (258 source files), test pass: 1987 passed, 24 skipped, 12 deselected. This includes `test_f60_docker_deploy.py` (AT-061, unchanged) and the shellcheck and `bash -n` tests.
- `git ls-files -s deploy/docker/deploy.sh`: `100755`.
- The tests run the script under `/bin/bash` (3.2 on macOS).

## Acceptance Tests Enabled

None. The task has no PRD acceptance tests; AT-061 is the regression guard and passes unchanged.

## Assumptions and Follow-ups

- Message wording is mine; tests assert the option name, value, path and `--image is ignored`.
- No test for the time zone trim (the script reads a fixed system path); it is covered by reading and by the existing time zone test.
- A mode 000 env file passes the check when run as root; not testable without a runtime skip.

## Standards Additions

None.
