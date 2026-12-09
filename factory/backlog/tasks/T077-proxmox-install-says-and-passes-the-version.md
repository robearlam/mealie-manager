# T077 — Proxmox install says and passes the version
Epic: E30
Milestone: M15
Depends on: T074
Size: S
Priority: 40
Acceptance tests: AT-068

## Summary

`deploy/proxmox/create-lxc.sh` says which version it deploys and installs with
`SETUPTOOLS_SCM_PRETEND_VERSION`, because the archive it pushes has no `.git` (PRD 012 change 4,
ADR-027 "Scripts").

## Scope

In scope:

- Work out the version as in T076: the helper run in a subshell from the repo root, plain, also in a
  dry run, never failing the script, `0.0.0` when it fails.
- Before pushing anything, always print `Deploying Mealie Manager <version> (commit <short sha>).`,
  then the existing dirty-tree notice with its wording unchanged (not printed for a clean tree).
- The `uv sync` line, for create and for `--update`, keeps `UV_PYTHON_INSTALL_DIR=...` and
  `uv sync --locked --no-dev` on one line and gains `SETUPTOOLS_SCM_PRETEND_VERSION=<version>`
  beside them, so the existing substring and order checks in AT-062 hold.
- Turning on AT-068, and updating any ordinary test that asserts the old output.

Out of scope: the README (T078); anything in the `--help` text beyond what the new line needs; a real
Proxmox run, which is by hand.

## Acceptance Criteria

- [ ] AT-068 is enabled (markers removed and nothing else changed) and passes.
- [ ] `--dry-run --update 123` on a checkout at `v0.2.0` prints `Deploying Mealie Manager 0.2.0
      (commit <short sha>).` before any push line, and its `uv sync` line includes
      `SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0`. Create does the same.
- [ ] A commit after the tag deploys its dev version; a copy with no git history deploys `0.0.0`.
- [ ] A dirty tree prints the unchanged notice after the version line; a clean tree prints none.
- [ ] AT-062 still passes unchanged, and `shellcheck` and `factory/validate all` pass.

## Notes

The script is `100755`; keep it so. Only `--help`, a bad option and `--dry-run` are tested
(ADR-026), so a Pass here means the output was read, not that a container was built.
