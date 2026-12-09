# Build Record — T069: Install and upgrade on Proxmox VE with one script

Task: T069
Run: RUN-2026-12-09-T069-BUILD

## Summary

Added `deploy/proxmox/create-lxc.sh`, modelled on `deploy/docker/deploy.sh`. It creates an unprivileged Debian 12 LXC with Mealie Manager installed natively (uv, a virtualenv, systemd), and `--update ID` replaces the code and restarts the service while keeping the env file, key and data. The uv version and the `ExecStart` command are read from the `Dockerfile` at run time. Usage errors exit 2 before any machine check. The key is written by shell builtins under `umask 077`, pushed, then removed from the host and the container's `/tmp`.

No real Proxmox run was made. The real-run paths (host and ctid checks, `pvesh`/`pveam`/`pct` calls, the 60 s network and health waits, failure output, key clean-up) were reviewed by reading only. No test may reach them (ADR-026); the tests cover `--help`, bad options and `--dry-run` against a stand-in host.

The script is committed with git mode 100755 (`git add --chmod=+x`, confirmed with `git ls-files -s`).

## Files Changed

- `deploy/proxmox/create-lxc.sh` (new, mode 100755)
- `tests/acceptance/test_f61_proxmox_lxc.py`: removed the skip markers, and the `pytest` import that became unused (ruff F401). Assertions unchanged.
- `tests/integration/test_proxmox_usage.py` (new): usage errors with no PRD example (`--update --dry-run`, missing value, non-numeric `--cores`, `--update` with create options, bad `--ip`), each exit 2.
- `factory/backlog/acceptance.toml`: AT-062 `enabled = true`.

## Validation Evidence

- `factory/validate all`: PASS (3/3)
  - lint: PASS (ruff check, 263 files formatted)
  - typecheck: PASS (mypy strict, 258 source files)
  - test: PASS, 1968 passed, 24 skipped (contract tests without `MEALIE_TEST_URL`), 12 deselected
- `uv run --locked pytest tests/acceptance/test_f61_proxmox_lxc.py -q`: 13 passed (bash syntax and shellcheck included, not skipped)

## Acceptance Tests Enabled

- AT-062: `tests/acceptance/test_f61_proxmox_lxc.py`, skip markers removed, `enabled = true` in `factory/backlog/acceptance.toml`.

## Assumptions and Follow-ups

- Unverified without a Proxmox host: `pct` option spelling, `pveam` output format, `pvesh get /cluster/nextid` quoting, `pct push --perms`, the uv installer's `UV_UNMANAGED_INSTALL` and URL, and systemd hardening in an unprivileged LXC. A first real run is advisable.
- A key file stays in the container's `/tmp` only if the `install` step fails between push and install; the host copy is always removed.
- No CI change. No new dependency.

## Standards Additions

- None.
