# Task Plan — T077: Proxmox install says and passes the version

Task: T077
Run: RUN-2026-12-09-T077-PLAN
Date: 2026-12-09

## Goal

`deploy/proxmox/create-lxc.sh` always prints `Deploying Mealie Manager <version> (commit <short sha>).` before it pushes anything, and installs the app with `SETUPTOOLS_SCM_PRETEND_VERSION=<version>`. The archive it pushes has no `.git`, so without this the container would build as `0.0.0` (PRD 012 change 4, ADR-027 "Scripts"). Create and `--update` behave the same.

## Acceptance Criteria

- AT-068 (`tests/acceptance/test_f67_proxmox_version.py`): remove the seven `@pytest.mark.skip(reason="pending: F67 proxmox version")` lines and change nothing else; all pass.
- On a checkout at `v0.2.0`, `--dry-run --update 123` prints the line `Deploying Mealie Manager 0.2.0 (commit <short sha>).` before the first `+ ` command line, and exactly one `+ ` line contains `uv sync --locked --no-dev`; it includes `SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0` and `UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python`. A create dry run does the same.
- One commit after the tag prints and installs `0.2.1.dev1+g<sha>`. A copy with no git history prints and installs `0.0.0` (commit shown as `unknown`), exit status 0.
- A dirty tree prints `Deploying commit <sha>; uncommitted changes are not included.` (wording unchanged) after the version line. A clean tree prints no such notice.
- AT-062 (`test_f61_proxmox_lxc.py`) passes unchanged. `shellcheck`, `bash -n` and `factory/validate all` pass. The file stays mode `100755`.

## Design

CLI surface only; no new options and no `--help` change. New stdout line, printed in dry runs and real runs, plain (not through `run`):

`Deploying Mealie Manager <version> (commit <short sha>).`

The `uv sync` command (one `run` call) becomes:

`pct exec <id> -- env UV_PYTHON_INSTALL_DIR=/opt/mealie-manager/python SETUPTOOLS_SCM_PRETEND_VERSION=<version> UV_COMPILE_BYTECODE=1 /usr/local/bin/uv sync --locked --no-dev --directory /opt/mealie-manager`

`UV_PYTHON_INSTALL_DIR=...` still precedes `uv sync --locked --no-dev` on one line, which keeps AT-062's substring and order checks true. The version contains only digits, `.`, `+`, letters, so it needs no quoting as an argv word.

## Approach

Mirror T076's `deploy.sh` (line 191 onward), which already does this. In `create-lxc.sh`:

1. Add a global `version=""`.
2. Change `report_tree` (called first by both `create` after `read_dockerfile`, and `update`) to:
   - compute `version="$(cd "$repo_root" && python3 deploy/release/version.py describe 2>/dev/null)" || version=""`, then `version="${version:-0.0.0}"`. This runs in a subshell, is not wrapped in `run` so a dry run shows the real value, and never fails under `set -e` because of the `||`.
   - compute `sha` as today (`git rev-parse --short HEAD`, fallback `unknown`).
   - always `printf 'Deploying Mealie Manager %s (commit %s).\n' "$version" "${sha:-unknown}"`.
   - then, only when `git status --porcelain` is non-empty, print the existing notice unchanged.
3. In `install_source`, add `SETUPTOOLS_SCM_PRETEND_VERSION=$version` to the `env` words of the `uv sync` line, directly after `UV_PYTHON_INSTALL_DIR=...`.

Both paths call `report_tree` before `install_source`, so no extra wiring is needed. The helper is the one place versions are worked out (ADR-027), so the script does not reimplement it.

Files: `deploy/proxmox/create-lxc.sh`, `tests/acceptance/test_f67_proxmox_version.py` (markers only). Check `tests/integration/test_proxmox_usage.py` and `test_f61_proxmox_lxc.py` for any assertion of the old output; AT-062 is not expected to need edits (it checks substrings, and the dirty tests use `in`).

## Slices

1. Edit `report_tree` (compute version, print version line, keep dirty notice after it) and the `uv sync` line in `install_source`.
2. Remove the seven skip markers in `test_f67_proxmox_version.py`.
3. Run `tests/acceptance/test_f67_proxmox_version.py`, `test_f61_proxmox_lxc.py`, `tests/integration/test_proxmox_usage.py`; fix any ordinary test that asserts the old output (task permits this).
4. Run `bash -n`, shellcheck test, then `factory/validate all`; confirm `git ls-files -s deploy/proxmox/create-lxc.sh` still shows `100755`.

## Test Plan

- Version line before first push, update and create: `test_f67_update_says_the_version_before_it_pushes_anything`, `test_f67_create_says_the_version_and_installs_with_it`.
- `uv sync` line includes the pretend version and `UV_PYTHON_INSTALL_DIR`: `test_f67_update_installs_with_the_version`, the create test.
- Dev version after the tag: `test_f67_a_commit_after_the_tag_deploys_its_dev_version`.
- `0.0.0` with no history: `test_f67_a_copy_with_no_git_history_deploys_version_zero`.
- Dirty notice order and clean tree: `test_f67_dirty_tree_notice_stays_after_the_version_line`, `test_f67_clean_tree_prints_the_version_line_and_no_dirty_notice`.
- Regression: AT-062 tests (`test_f61_*`) unchanged, including the shellcheck and usage tests.

## Risks

- The helper needs `python3` on the Proxmox host; a missing one yields `0.0.0` rather than failure, as specified. A real Proxmox run is by hand only (ADR-026), so a pass here means the dry-run output was read.
- `set -e` with the command substitution: the `|| version=""` form guards it, as in `deploy.sh`.
- A dirty tree's helper output could carry a dirty suffix; the test expects `0.2.0` for an untracked file, which is the helper's behaviour (T073/T074), not changed here.
- The pushed archive is `git archive HEAD`, so the version describes HEAD, not uncommitted changes; the existing notice already says so.

## Decisions

- Version is computed inside `report_tree` (rather than a new function) because it already runs first on both create and update and already holds the sha — one place, one line printed.
- Commit shows `unknown` when git gives no sha, reusing the existing fallback — keeps the line well formed for a copy with no history.
- `SETUPTOOLS_SCM_PRETEND_VERSION` goes right after `UV_PYTHON_INSTALL_DIR` in the `env` words — satisfies "beside them" and AT-062's order checks.
