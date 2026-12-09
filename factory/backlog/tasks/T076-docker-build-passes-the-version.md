# T076 — Docker builds pass the version
Epic: E30
Milestone: M15
Depends on: T074
Size: S
Priority: 30
Acceptance tests: AT-067

## Summary

`deploy/docker/deploy.sh --build` builds with `--build-arg APP_VERSION=<version>` from the helper,
and `docker-compose.yml` passes the version through too, so no local build shows `0.0.0` by accident
(PRD 012 change 3, ADR-027 "Scripts"; T072 follow-up).

## Scope

In scope:

- In `deploy.sh`, work out the version in a subshell from the repo root with
  `python3 deploy/release/version.py describe`, plain (not through `run`), also in a dry run, and
  never failing the script: any failure gives `0.0.0`.
- `--build` prints and runs `docker build --build-arg APP_VERSION=<version> -t mealie-manager:local
  <root>`. Without `--build` nothing changes.
- Removing the one superseded test, `test_f60_dry_run_build_builds_this_checkout` (AT-061), from
  `test_f60_docker_deploy.py`, and updating `tests/integration/test_docker_deploy.py` where it
  asserts the old build line. The other tests in both files stay.
- `docker-compose.yml`: `build:` gains `args: APP_VERSION: ${APP_VERSION:-0.0.0}`, with a test that
  reads the file.
- Turning on AT-067.

Out of scope: the default image (unchanged); the README (T078); making compose run the helper, which
it cannot.

## Acceptance Criteria

- [ ] AT-067 is enabled (markers removed and nothing else changed) and passes.
- [ ] On a checkout at the `v0.2.0` tag, `--dry-run --build` prints `+ docker build --build-arg
      APP_VERSION=0.2.0 -t mealie-manager:local <repo root>`.
- [ ] A commit after the tag builds with its dev version, and a checkout with no `.git` or no
      `python3` builds with `0.0.0`, exit status 0.
- [ ] `test_f60_dry_run_build_builds_this_checkout` is removed and the other AT-061 tests still pass.
- [ ] `docker-compose.yml` passes `APP_VERSION` with a `0.0.0` default and still validates.
- [ ] `shellcheck` passes on `deploy.sh` and `factory/validate all` passes.

## Notes

AT-067 uses `checkout_with_scripts` and `release_helpers.Repo`. The script must stay a `100755`
file; use `git add --chmod=+x` only if the mode is lost.
