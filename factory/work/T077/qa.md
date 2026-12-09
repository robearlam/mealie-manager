# QA Review — T077: Proxmox install says and passes the version

Run: RUN-2026-12-09-T077-QA

## Verdict

Pass

## Acceptance Criteria Review

- AT-068, seven skip markers removed and nothing else changed: Met. The diff of `tests/acceptance/test_f67_proxmox_version.py` shows only seven `@pytest.mark.skip` lines removed. It also drops the `import pytest` line, which became unused. No assertion changed. All seven tests pass in `factory/validate all`.
- Version line before the first `+ ` command, for `--update` and create: Met. `report_tree` in `deploy/proxmox/create-lxc.sh` prints `Deploying Mealie Manager <version> (commit <sha|unknown>).` with plain `printf`. Both create and update call it before `install_source`. `test_f67_update_says_the_version_before_it_pushes_anything` and the create test cover this.
- The `uv sync` line carries `SETUPTOOLS_SCM_PRETEND_VERSION` and `UV_PYTHON_INSTALL_DIR`: Met. `install_source` is still one `run` call, with the new variable placed right after `UV_PYTHON_INSTALL_DIR`. AT-062's substring and order checks still pass.
- A commit after the tag gives `0.2.1.dev1+g<sha>`, and a copy with no history gives `0.0.0` with exit 0: Met. The helper call is wrapped in `|| version=""` and then `${version:-0.0.0}`, so it is safe under `set -e`. Both cases have a test.
- Dirty notice after the version line, unchanged wording, absent on a clean tree: Met. The notice is the unchanged `printf` and sits after the version line, guarded by the non-empty `git status --porcelain` check.
- AT-062 unchanged and passing, lint, typecheck and full tests pass, file mode stays 100755: Met. I reran `factory/validate all`: lint pass, typecheck pass, 2048 passed, 25 skipped, 12 deselected. The diff shows no mode change and no edits to `test_f61_*`.

The two extra edits Build made are acceptable:

- `factory/backlog/acceptance.toml` AT-068 set to `enabled = true`. The entry's path is `tests/acceptance/test_f67_proxmox_version.py` and its task is T077. Enabling it is what delivering the task means, and it is the only change to the file.
- Removing `import pytest` from the F67 test file. Nothing in the file used it after the markers went, and ruff would reject an unused import. No assertion was touched, so this is acceptable.

## Correctness Pass Findings

The correctness pass was skipped (small change, no findings), so there is nothing to resolve.

## Issues

None. I found no blocking or non-blocking issues.

- The change touches no `.github/workflows/` files.
- The diff does not touch any earlier increment's active acceptance tests.
- The tests use the shared helpers `deploy_helpers`, `release_helpers` and `FakeHost`. They define no stand-in classes of their own.
- The change makes no real Docker, Proxmox or network calls, and the work is limited to the dry-run path (ADR-026).

## Test Coverage Review

Each criterion has a test that would fail without the change:

- Version line placed before the first command: the update test.
- `uv sync` carries the pretend version beside the Python install dir: the update test and the create test.
- Dev version after the tag: `test_f67_a_commit_after_the_tag_deploys_its_dev_version`.
- `0.0.0` with no history: `test_f67_a_copy_with_no_git_history_deploys_version_zero`.
- Dirty notice order: `test_f67_dirty_tree_notice_stays_after_the_version_line`.
- Clean tree has no notice: `test_f67_clean_tree_prints_the_version_line_and_no_dirty_notice`.

Not checked: a real Proxmox run, which is by hand only (ADR-026). The contract tests also skipped because `MEALIE_TEST_URL` is not set, which is normal and unrelated to this task.

## Follow-ups

None.
