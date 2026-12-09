# Build Record — T067: Deploy to a Docker host with one script

Task: T067
Run: RUN-2026-12-09-T067-BUILD-REV3
Date: 2026-12-09
Commit: fac883f (implementation); this pass changes records only

## Summary

`deploy/docker/deploy.sh` creates a Mealie Manager container and upgrades it when run again, as the
plan describes (usage and exit codes, docker and curl checks, private env file made once, host-path
volume ownership, pull or build, replace the container, health poll, dry run). It was committed in
fac883f by RUN-2026-12-09-T067-BUILD. No `src/`, UI, data model or CI change.

This pass read the script, its tests and the diff of the config and acceptance files against the
plan, found no defect, and changed no code.

**File mode.** The earlier block is resolved. `git ls-files -s` shows `100755` for the script and
`git status` no longer lists it, so the file on disk is executable too. A later edit of the script
must keep `100755` in both places.

**Not proven.** No run against a real Docker daemon; `docker` is exercised only against the stub.
The bash version used by the tests was not checked, so bash 3.2 compatibility rests on the
constructs used and still needs QA's reading.

## Files Changed

By the task (fac883f):

| File | Change |
|---|---|
| `deploy/docker/deploy.sh` | new, mode 100755 |
| `tests/integration/test_docker_deploy.py` | new, 8 tests (health ok and failing, missing curl, missing option value x2, bad timeout, default time zone, dry run with a host path) |
| `tests/acceptance/test_f60_docker_deploy.py` | removed the 11 skip lines, nothing else |
| `factory/backlog/acceptance.toml` | AT-061 `enabled = true` |
| `pyproject.toml`, `uv.lock` | `uv add --dev shellcheck-py` (locked 0.11.0.1) |
| `.gitignore` | added `mealie-manager.env` |

By this pass: `factory/work/T067/build.md`, and `factory/work/T067/notes.md` committed as found.

## Validation Evidence

Both run in this pass.

| Command | Result |
|---|---|
| `factory/validate all` | PASS 3/3: lint pass (262 files formatted); typecheck pass (257 source files); test 1950 passed, 37 skipped, 12 deselected |
| `uv run pytest tests/integration/test_docker_deploy.py tests/acceptance/test_f60_docker_deploy.py` | 19 passed, none skipped (includes the shellcheck test) |

## Acceptance Tests Enabled

- AT-061, `tests/acceptance/test_f60_docker_deploy.py` (11 tests), all passing.

## Assumptions and Follow-ups

- The message for a non-numeric `MM_DEPLOY_HEALTH_TIMEOUT` (the plan leaves the wording open) is
  `MM_DEPLOY_HEALTH_TIMEOUT must be a whole number of seconds.`
- The first real deployment on a Docker host is a manual check.
- For the factory: Build could not set the executable bit on disk (see `notes.md`), so the Proxmox
  script (`deploy/proxmox/create-lxc.sh`) is likely to hit the same block.

## Standards Additions

None.
