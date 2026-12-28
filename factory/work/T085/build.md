# Build Record — T085: Give recipes levels from the AI, including cost

Task: T085
Run: RUN-2026-12-28-T085-BUILD
Date: 2026-12-28

## Summary

The one recipe classification request now also asks for calorie, protein and cost levels.
`classify_recipes` returns `dict[str, RecipeLabels]` (meals and levels). Levels are stored in
`recipe_ai_levels` in the same commit as the meal fit, and merged onto `Recipe.levels` (Mealie wins,
measure by measure) for the planner, swap options, chips and summary figures. A recipe is pending
when either row is missing or stale. No migration and no template change.

## Files Changed

- `src/mealie_manager/domain/levels.py`: `ai_levels`, `merge_levels`.
- `src/mealie_manager/domain/models.py`: `RecipeLabels`.
- `src/mealie_manager/clients/llm/base.py`: prompt, parser, protocol and mixin.
- `src/mealie_manager/db/repositories.py`: `level_rows`, `upsert_levels`.
- `src/mealie_manager/services/classification.py`: `ClassificationResult.levels`, `with_ai_levels`,
  pending rule, batch storage.
- `src/mealie_manager/services/planning.py`, `services/plan_editing.py`: use merged levels.
- `tests/fakes/fake_llm.py`: `FakeClassifier.levels`.
- `tests/unit/`: new cases in `test_levels.py`, `test_llm_classification_parser.py`,
  `test_fake_classifier.py`.
- `tests/integration/`: new cases for the three adapters, the classification service and plan
  editing.
- `tests/smoke/test_llm_providers.py`: expects all three levels (not run; live, billed calls).
- `tests/acceptance/test_f79_ai_levels.py`: skip markers removed only.
- `factory/backlog/acceptance.toml`: AT-080 enabled.
- Earlier assertions rewrapped in `RecipeLabels(...)`, plus one return annotation in
  `test_suggestion_service.py`, as the plan lists. No assertion removed or loosened.

Commit: 3654682.

## Validation Evidence

- `factory/validate all` (first run): FAIL, 2/3. Lint reported 4 files to reformat; typecheck
  passed (287 source files); tests 2217 passed, 61 skipped, 12 deselected.
- `uv run ruff format .`: 4 files reformatted.
- `factory/validate all` (second run): PASS, 3/3. ruff check and format clean; mypy no issues in
  287 source files; pytest 2217 passed, 61 skipped, 12 deselected, 11 warnings. The skips include
  the contract tests (`MEALIE_TEST_URL` not set) and pending acceptance tests of later tasks.

## Acceptance Tests Enabled

- AT-080, `tests/acceptance/test_f79_ai_levels.py` (all tests, passing).

## Assumptions and Follow-ups

- The smoke test was updated but not run; the real providers' replies with levels are unverified.
- The first run after the upgrade classifies the whole library again (expected, plan Risks).
- No standards additions.
