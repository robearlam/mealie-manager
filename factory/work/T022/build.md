# T022 Build record

Run: RUN-2026-12-01-T022-BUILD-REV2 (finishing pass after 0f1183e and the human commit 4be82e4).

## Summary

This pass finished the two plan items the earlier pass left undone.

- **uv pin:** the Dockerfile now copies uv from `ghcr.io/astral-sh/uv:0.13.10`, with a one-line comment saying why. The version comes from `factory/work/T022/human-input.md` (commit 4be82e4). I did not run `uv --version`. `test_dockerfile_pins_the_uv_image` requires exactly one such `COPY --from` line and a tag that matches `x.y.z`, so `latest` fails it.
- **`.env.example`:** the human-supplied file is used unchanged. `MEALIE_MANAGER_SECRET_KEY=change-me` is 9 characters, and `MEALIE_MANAGER_DATA_DIR` is commented out. I wrote nothing to `.env*`. `test_env_example_has_a_placeholder_key_and_no_real_secret` checks that the key is present and shorter than 32 characters, and that the data-dir line is commented out.
- **ADR-005 against FakeMealie and MealieClient:** I compared them by reading. Every ADR-005 table path matches a route registered in `tests/fakes/fake_mealie.py` and the path in the matching `MealieClient` method. That covers the public `/api/app/about`, `/api/recipes` and `/api/recipes/{slug}`, `/api/households/mealplans` with its GET, POST and `DELETE .../{id}`, `/api/households/shopping/lists`, `.../lists/{id}/recipe/{recipe_id}`, `/api/recipes/test-scrape-url` and `/api/recipes/create/url`. No mismatch, so no edit.
- **Browser flakiness:** `uv run pytest tests/browser` passed twice in a row on its own (3 passed each time, about 2.5 s), and once more inside `factory/validate all`. That is three passes, not a large sample. The `networkidle` replacement from the earlier pass held up.

Earlier-pass work (0f1183e), unchanged: the CI/compose tag-pin test, the README bind-mount section, the `commit_plan_field` helper and the `networkidle` test. No edit under `.github/` and no change in CI.

Limits:
- The contract tests skip locally because `MEALIE_TEST_URL` is unset. The real-Mealie proof is the PR's CI run.
- I did not run `docker build`. The CI `docker` job covers it, and this pass changed only the tag.
- The ADR-005 comparison is a read-through, not a run against a real Mealie.

## Files Changed

- `Dockerfile`: pin uv to 0.13.10, add a comment.
- `tests/unit/test_packaging.py`: add `test_dockerfile_pins_the_uv_image` and `test_env_example_has_a_placeholder_key_and_no_real_secret`.
- `.env.example`: added by a human in 4be82e4, unchanged here.

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: PASS (ruff check clean, 160 files formatted).
  - typecheck: PASS (mypy strict, 155 source files).
  - test: PASS, 1039 passed, 17 skipped (contract, `MEALIE_TEST_URL` not set), 3 deselected (smoke), 3 warnings.
- `uv run pytest tests/browser -q`, run twice: 3 passed each time.

## Acceptance Tests Enabled

None. The task lists no PRD acceptance tests.
