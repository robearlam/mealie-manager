# Build Record — T077: Proxmox install says and passes the version

Run: RUN-2026-12-09-T077-BUILD

## Summary

`report_tree` in `deploy/proxmox/create-lxc.sh` now works out the version with `deploy/release/version.py describe` (falling back to `0.0.0`), always prints `Deploying Mealie Manager <version> (commit <sha|unknown>).`, then prints the unchanged dirty-tree notice when the tree is dirty. `install_source` adds `SETUPTOOLS_SCM_PRETEND_VERSION=$version` to the `uv sync` env words, after `UV_PYTHON_INSTALL_DIR`. A global `version=""` was added. Create and `--update` both call `report_tree` first, so both behave the same.

## Files Changed

- `deploy/proxmox/create-lxc.sh` (mode unchanged)
- `tests/acceptance/test_f67_proxmox_version.py` (removed seven skip markers; also removed the now-unused `import pytest`, which ruff would otherwise reject)
- `factory/backlog/acceptance.toml` (AT-068 `enabled = true`)

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (268 source files); test pass: 2048 passed, 25 skipped, 12 deselected.
- Includes AT-062 (`test_f61_proxmox_lxc.py`) unchanged and passing, with the shellcheck and usage tests.
- No real Proxmox run (ADR-026); dry-run output only.

## Acceptance Tests Enabled

- AT-068: `tests/acceptance/test_f67_proxmox_version.py` (seven tests), skip markers removed, `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Needs `python3` on the Proxmox host; a missing one gives `0.0.0` rather than failure, as specified.
- No CI changes. No standards additions.
