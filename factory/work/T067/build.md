# Build Record — T067: Deploy to a Docker host with one script

Task: T067
Run: RUN-2026-12-09-T067-BUILD
Date: 2026-12-09
Commit: fac883f

## Summary

Added `deploy/docker/deploy.sh`, which creates a Mealie Manager container and upgrades it when run
again, as the plan describes (usage and exit codes, docker and curl checks, private env file made
once, host-path volume ownership, pull or build, replace the container, health poll, dry run).
No `src/`, UI, data model or CI change.

**Working-tree mode.** The script is committed as `100755` (`git ls-files -s` shows `100755`, and the
commit printed `create mode 100755 deploy/docker/deploy.sh`). The file on disk is still `0644`, so
`git status` shows ` M deploy/docker/deploy.sh` with only `old mode 100755 / new mode 100644`.
`git restore` and then `chmod +x deploy/docker/deploy.sh` (as the coordinator asked) were both
denied, and I did not try another way. `factory-state` refuses to advance Build while the script
shows as modified ("Build left uncommitted changes"), so the mode has to be fixed outside this
agent's permissions: `chmod +x deploy/docker/deploy.sh` from the project root. A later plain `git add` of the script (or
`git add -A`) would put it back to `100644`; any later pass that edits it must stage it with
`git add --chmod=+x deploy/docker/deploy.sh` and re-check.

**Not proven.** No run against a real Docker daemon; `docker` is exercised only against the stub.
The bash version used by the tests was not checked (`bash --version` was denied), so bash 3.2
compatibility rests on the constructs used and still needs QA's reading.

## Files Changed

| File | Change |
|---|---|
| `deploy/docker/deploy.sh` | new, mode 100755 |
| `tests/integration/test_docker_deploy.py` | new, 8 tests (health ok and failing, missing curl, missing option value x2, bad timeout, default time zone, dry run with a host path) |
| `tests/acceptance/test_f60_docker_deploy.py` | removed the 11 skip lines, nothing else |
| `factory/backlog/acceptance.toml` | AT-061 `enabled = true` |
| `pyproject.toml`, `uv.lock` | `uv add --dev shellcheck-py` (locked 0.11.0.1) |
| `.gitignore` | added `mealie-manager.env` |

## Validation Evidence

| Command | Result |
|---|---|
| `uv run pytest tests/integration/test_docker_deploy.py tests/acceptance/test_f60_docker_deploy.py` | 19 passed, none skipped (includes the shellcheck test) |
| `factory/validate all` (round 1) | FAIL: lint E501 on the new test file's docstring; typecheck pass; test 1950 passed, 37 skipped, 12 deselected |
| `factory/validate all` (round 2, after shortening the docstring) | PASS 3/3: lint pass; typecheck pass (257 source files); test 1950 passed, 37 skipped, 12 deselected |

## Acceptance Tests Enabled

- AT-061, `tests/acceptance/test_f60_docker_deploy.py` (11 tests), all passing.

## Assumptions and Follow-ups

- The message for a non-numeric `MM_DEPLOY_HEALTH_TIMEOUT` (the plan leaves the wording open) is
  `MM_DEPLOY_HEALTH_TIMEOUT must be a whole number of seconds.`
- The first real deployment on a Docker host is a manual check.

## Standards Additions

None.
