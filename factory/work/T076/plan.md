# Task Plan — T076: Docker builds pass the version

Task: T076
Run: RUN-2026-12-09-T076-PLAN
Date: 2026-12-09

## Goal

`deploy/docker/deploy.sh --build` labels the image it builds with the checkout's version, taken from
`deploy/release/version.py describe`, and `docker-compose.yml` passes `APP_VERSION` through to the
same Dockerfile build arg. A local build then shows its real version in the footer and `/healthz`
instead of `0.0.0` by accident (PRD 012 change 3, ADR-027 "Scripts").

## Acceptance Criteria

- AT-067 (`tests/acceptance/test_f66_docker_build_version.py`, four tests) is enabled by deleting
  the four `@pytest.mark.skip(reason="pending: F66 docker build version")` lines and changing nothing
  else, and passes.
- On a checkout at the `v0.2.0` tag, `deploy.sh --dry-run --build --port 9000` prints exactly
  `+ docker build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local <repo root>`, no
  `docker pull`, and one `docker run` ending in `mealie-manager:local`.
- One commit after the tag prints `APP_VERSION=0.2.1.dev1+g<sha>`. A checkout with no `.git` prints
  `APP_VERSION=0.0.0`. In both cases the script exits 0.
- If the helper cannot run for any reason (no `python3`, helper missing or failing, empty output),
  the version is `0.0.0`, the script does not fail, and the lookup prints nothing of its own.
- The lookup runs plain (not through `run`), so it also runs in a dry run. A real `--build` runs
  `docker build --build-arg APP_VERSION=<version> -t mealie-manager:local <root>`.
- Without `--build`, output is unchanged: `docker pull ghcr.io/robearlam/mealie-manager:latest`, no
  `docker build` or `APP_VERSION`, and the version does not appear in stdout.
- `test_f60_dry_run_build_builds_this_checkout` (AT-061) is removed. The other tests in
  `test_f60_docker_deploy.py` still pass. `tests/integration/test_docker_deploy.py` no longer asserts
  the old build line (`+ docker build -t mealie-manager:local `).
- `docker-compose.yml`: the `mealie-manager` service has `build:` with `context: .` and
  `args: APP_VERSION: ${APP_VERSION:-0.0.0}`, and the file stays valid compose. A test reads the file.
- `shellcheck` is clean on `deploy.sh`, the file stays mode `100755`, and `factory/validate all`
  passes.

## Design

CLI surface (`deploy/docker/deploy.sh`): no new options. Only the `--build` command line changes:

```
docker build --build-arg APP_VERSION=<version> -t mealie-manager:local <repo root>
```

`<version>` is the single line `python3 deploy/release/version.py describe` prints from the repo root,
or `0.0.0`. In a dry run the line is printed with the `+ ` prefix by `run`, as now.

Compose: `mealie-manager.build` becomes a mapping:

```yaml
    build:
      context: .
      args:
        APP_VERSION: ${APP_VERSION:-0.0.0}
```

Compose cannot run the helper, so a user who wants a version sets `APP_VERSION` in the shell or an
`.env` file. This is documented in T078 and not here.

No UI, route or data-model change.

## Approach

In `deploy.sh`, the `--build` branch near the end already computes `repo_root`. Add the version
lookup right after it, as a subshell so the script's working directory does not change and `set -e`
cannot trip:

```bash
version="$(cd "$repo_root" && python3 deploy/release/version.py describe 2>/dev/null)" || version=""
version="${version:-0.0.0}"
run docker build --build-arg "APP_VERSION=$version" -t "$image" "$repo_root"
```

Why this shape:

- `|| version=""` stops a failing lookup from ending the script under `set -euo pipefail`, and
  the `:-0.0.0` default covers both a failure and empty output.
- `2>/dev/null` keeps helper errors out of the output, so "no `.git`" prints nothing extra.
- The lookup is not wrapped in `run`, so a dry run shows the real version (ADR-027).
- If `python3` is missing, the shell reports "command not found" on stderr, which the redirect
  hides because it is inside the substitution.
- `run` prints `"$*"`, so the printed line is `+ docker build --build-arg APP_VERSION=0.2.0 -t
  mealie-manager:local <root>`. This matches AT-067 exactly.

The helper's version, such as `0.2.1.dev1+g<sha>`, has no spaces, so it is safe as a build arg.

Tests: AT-067 already exists and is complete, so Build only removes the skip markers. The superseded
AT-061 test is deleted, and the one integration assertion changes to the new line. The compose check
is a small text test, because adding a YAML dependency is not warranted.

Files:

- `deploy/docker/deploy.sh`
- `docker-compose.yml`
- `tests/acceptance/test_f66_docker_build_version.py` (remove four skip lines only)
- `tests/acceptance/test_f60_docker_deploy.py` (remove one test)
- `tests/integration/test_docker_deploy.py` (update one assertion, add the failing-helper test)
- `tests/integration/test_compose_version.py` (new)

## Slices

1. `deploy.sh`: add the version lookup and the `--build-arg` to the build line. Run
   `shellcheck deploy/docker/deploy.sh` and `bash -n`.
2. Tests for the script:
   - delete the four skip markers in `test_f66_docker_build_version.py`;
   - delete `test_f60_dry_run_build_builds_this_checkout`, and drop any import or constant it alone
     used, so ruff stays clean;
   - in `test_image_with_build_prints_a_note`, change the assertion to
     `"+ docker build --build-arg APP_VERSION="` in `result.stdout` and `-t mealie-manager:local ` in it.
3. `docker-compose.yml`: change `build: .` to the mapping above.
4. Add `tests/integration/test_compose_version.py`: read the file text and assert the
   `mealie-manager` service's `build` block has `context: .` and the line
   `APP_VERSION: ${APP_VERSION:-0.0.0}`. Use a regex over the service block, or the section between
   `mealie-manager:` and `volumes:`.
5. Add a lookup-failure test in `test_docker_deploy.py`. Copy `deploy.sh` into a `tmp_path` folder
   laid out as `deploy/docker/deploy.sh` with no `deploy/release/version.py`, run with `--dry-run
   --build`, and assert exit 0 and `APP_VERSION=0.0.0` in the build line. This covers "helper fails"
   without needing to hide `python3`.
6. Run `factory/validate all`. Confirm the mode of `deploy.sh` is still 100755 with
   `git ls-files -s deploy/docker/deploy.sh`.

## Test Plan

| Criterion | Proof |
|---|---|
| AT-067 enabled and passing | the four tests in `test_f66_docker_build_version.py` |
| tagged checkout prints `APP_VERSION=0.2.0` | `test_f66_dry_run_build_passes_the_tagged_version` |
| dev version after the tag | `test_f66_a_commit_after_the_tag_builds_a_dev_version` |
| no `.git` gives `0.0.0`, exit 0 | `test_f66_a_checkout_with_no_git_history_builds_version_zero` |
| no `--build`, nothing changes | `test_f66_without_build_nothing_changes` |
| helper failing or missing gives `0.0.0` | new integration test in `test_docker_deploy.py` |
| `--image` with `--build` note and new build line | updated `test_image_with_build_prints_a_note` |
| old AT-061 test removed, rest pass | `test_f60_docker_deploy.py` run in full |
| compose passes `APP_VERSION` with default | new `test_compose_version.py` |
| shellcheck, mode, whole suite | `factory/validate all`; the existing shellcheck test for `deploy/` scripts; `git ls-files -s` |

## Risks

- A failing lookup under `set -e`. The `|| version=""` guard and the integration test cover it.
- `git describe` in a throwaway repo finding a parent repository's tags. AT-067 builds the checkout
  under `tmp_path`, and the helper already handles it (T074).
- The `python3` found on `PATH` in the real world may be old. The helper is stdlib only and the
  fallback is `0.0.0`.
- Compose users who do not set `APP_VERSION` still get `0.0.0`. This is accepted, as the task puts
  making compose run the helper out of scope.

## Decisions

- Version lookup placed inside the `--build` branch, after the existing `repo_root` line — the version
  is only used there, and without `--build` nothing may change.
- Failure handled with `|| version=""` plus `${version:-0.0.0}` and `2>/dev/null` — covers non-zero
  exit, empty output and a missing `python3` in one line, and never fails the script.
- Compose check is a plain-text test, not a YAML parse — avoids a new dependency for one assertion.
- Helper-failure coverage by copying the script into a folder without the helper — simulates the
  failure deterministically without removing `python3` from `PATH`.
