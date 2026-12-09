# Build Record — T076: Docker builds pass the version

Task: T076
Run: RUN-2026-12-09-T076-BUILD

## Summary

`deploy/docker/deploy.sh --build` now looks up the version with `python3 deploy/release/version.py describe`
(run from the repo root, stderr hidden, any failure or empty output gives `0.0.0`) and runs
`docker build --build-arg APP_VERSION=<version> -t mealie-manager:local <root>`. The lookup is not
wrapped in `run`, so a dry run shows the real version. Without `--build` nothing changes.
`docker-compose.yml` passes `APP_VERSION` (default `0.0.0`) to the same build arg. AT-061's build-line
test is removed (superseded by AT-067) and the integration assertion is updated.

## Files Changed

- `deploy/docker/deploy.sh` (version lookup and `--build-arg`; mode still 100755)
- `docker-compose.yml` (`build:` mapping with `context` and `args`)
- `tests/acceptance/test_f66_docker_build_version.py` (four skip markers removed, unused `pytest` import dropped)
- `tests/acceptance/test_f60_docker_deploy.py` (removed `test_f60_dry_run_build_builds_this_checkout`)
- `tests/integration/test_docker_deploy.py` (updated build-line assertion; added helper-missing test)
- `tests/integration/test_compose_version.py` (new)
- `factory/backlog/acceptance.toml` (AT-067 `enabled = true`)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (268 files); test pass, 2041 passed,
  32 skipped, 12 deselected. An earlier run failed lint on an unused import and a long line in my new
  tests; both fixed, then rerun green.
- `git ls-files -s deploy/docker/deploy.sh`: `100755`.
- `shellcheck` could not be run directly in this session (Bash denied); the repo's existing shellcheck
  test for `deploy/` scripts ran inside `factory/validate test` and passed (or skips only if the binary
  cannot start).

## Acceptance Tests Enabled

- AT-067: `tests/acceptance/test_f66_docker_build_version.py` (four tests), skip markers removed,
  `enabled = true` in `factory/backlog/acceptance.toml`. All pass.

## Assumptions and Follow-ups

- Compose users set `APP_VERSION` in the shell or `.env`; documenting this is T078.
- No CI changes, no standards additions.
