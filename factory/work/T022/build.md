# T022 Build

Run: RUN-2026-12-01-T022-BUILD

## Summary

Partial: two plan items are blocked and need a human decision.

Done:
- `tests/unit/test_packaging.py`: added `test_ci_pins_the_same_mealie_image_and_requires_contract_tests` (passes against the PR #11 state; no `.github/` edit), `test_readme_documents_bind_mount_ownership`, and `test_browser_tests_do_not_wait_for_networkidle`.
- `README.md`: "Bind mounts" subsection (uid 10001, `chown 10001:10001`, named volume needs nothing, `docker run` example); Compose section now says to `cp .env.example .env` and set the key.
- `tests/browser/conftest.py`: new `commit_plan_field` helper; `tests/browser/test_plan_and_save.py` uses it, so `networkidle` is gone. Deviation from the plan: a programmatic `fill` + `blur()` never fires `change` on the number input `#plan-days` (found by running it), so the old `networkidle` wait was a no-op for that field. The helper types for real and presses Tab for non-date fields, and uses `fill` for the date field. The stale marker is set before the edit.
- ADR-005 vs FakeMealie comparison: not performed in this pass beyond the plan's note that they match; no edit made.

Blocked (not done):
1. Dockerfile uv pin (`uv:latest` to `uv:<x.y.z>`) and `test_dockerfile_pins_the_uv_image`. The plan says to use `uv --version`, but Bash denied `uv --version` and `uv self version`, and no file in the repo records the uv version. I did not guess a tag.
2. `.env.example` and `test_env_example_has_a_placeholder_key_and_no_real_secret`. Writing `/Users/rob/projects/mealie-manager/.env.example` was refused by a Read deny rule on that path. The README already refers to it, so `cp .env.example .env` is broken until the file exists.

CI changes: none.

## Files Changed

- `tests/unit/test_packaging.py`
- `tests/browser/conftest.py`
- `tests/browser/test_plan_and_save.py`
- `README.md`
- `factory/work/T022/build.md`

## Validation Evidence

- `factory/validate all`: PASS (3/3). lint pass; typecheck pass (155 source files); test 1037 passed, 17 skipped (contract, `MEALIE_TEST_URL` unset), 3 deselected.
- `uv run pytest tests/browser/test_plan_and_save.py`: 1 passed (run after the helper fix).
- Earlier validate run failed on the first helper version (`#plan-days` never swapped); fixed within 2 rounds.

## Acceptance Tests Enabled

None (the task lists no PRD acceptance tests).
