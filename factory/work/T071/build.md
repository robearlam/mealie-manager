# Build Record — T071

Run: RUN-2026-12-09-T071-BUILD

## Summary

Added `## Deploying` to `README.md` after `### Bind mounts`, with `### Published image`, `### Docker host` and `### Proxmox VE LXC`. Options, defaults and examples were compared by hand with the usage text and code of `deploy/docker/deploy.sh` and `deploy/proxmox/create-lxc.sh`. `--help` runs were denied by the sandbox, so I read the scripts instead. The diff to `README.md` is additions only. Removed the three skip markers in the AT-063 test file, and the `import pytest` they left unused. Set AT-063 `enabled = true`, as T069 did.

## Files Changed

- `README.md`: new `## Deploying` section.
- `tests/acceptance/test_f62_readme_deploying.py`: skip markers and unused `import pytest` removed.
- `factory/backlog/acceptance.toml`: AT-063 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS. lint pass, typecheck pass (258 files), test pass (1990 passed, 21 skipped, 12 deselected).

## Acceptance Tests Enabled

- AT-063: `tests/acceptance/test_f62_readme_deploying.py` (3 tests), passing.

## Assumptions and Follow-ups

- `MM_DEPLOY_HEALTH_TIMEOUT` is not documented (test hook).
- Standards Additions: none.
