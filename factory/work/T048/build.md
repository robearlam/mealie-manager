# T048 Build — Remove the approximate notice

Run: RUN-2026-12-02-T048-BUILD

## Summary

The plan page no longer shows "Approximate plan: the search was cut short". The one conditional
paragraph in `partials/plan_grid.html`, its `approximate_text` argument and the `PLAN_APPROXIMATE`
message are gone. The planner budget and the stored `plans.exhaustive` flag are unchanged.
Commit: `7edf7ac`.

Slice 1 check: after enabling AT-037 and before the change,
`uv run pytest tests/acceptance/test_f36_no_approximate_notice.py` failed on the
`"Approximate plan" not in response.text` assertion (1 failed).

Assumptions and follow-ups:

- `PlanView.exhaustive` now has no web reader. It is kept, as the plan says.
- No CSS change: the notice had no rule of its own.
- No visual comparison was run. `factory/validate screens` reports "not configured in
  factory.toml", and there is no screenshot test for the plan page. The plan assigns the AC5 view
  at about 1280px and 390px to QA. Both mockups show no notice, and the template diff only removes
  the one paragraph.
- `factory/decisions.md` was already modified when this run started; it is not in the commit.

## Files Changed

- `src/mealie_manager/web/templates/partials/plan_grid.html`: removed the `plan-approximate` line.
- `src/mealie_manager/web/routes/pages.py`: removed the import and the `approximate_text` argument.
- `src/mealie_manager/messages.py`: removed `PLAN_APPROXIMATE` and its comment.
- `tests/acceptance/test_f36_no_approximate_notice.py`: removed the skip marker and the then-unused
  `import pytest`; assertions unchanged.
- `tests/integration/test_plan_routes.py`: the three notice tests now assert the stored flag and no
  notice; two are renamed; one helper `_assert_no_notice` replaces the old constant and helper.
- `factory/backlog/acceptance.toml`: AT-037 `enabled = true`.

## Validation Evidence

`factory/validate all` (one round): PASS, 3/3.

| Check | Result |
|---|---|
| lint (`ruff check`, `ruff format --check`) | PASS, 215 files already formatted |
| typecheck (`mypy`) | PASS, no issues in 210 source files |
| test (`pytest`) | PASS, 1530 passed, 35 skipped, 9 deselected, 3 warnings |

`factory/validate screens`: FAIL, "not configured in factory.toml". It did not run and is not
counted as passed; it is not part of `all`.

AC4: `grep -rnIE "PLAN_APPROXIMATE|approximate_text|plan-approximate" src` found no matches.

## Acceptance Tests Enabled

- AT-037 (`tests/acceptance/test_f36_no_approximate_notice.py`): enabled and passing.
