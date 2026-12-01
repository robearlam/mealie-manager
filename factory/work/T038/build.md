# Build — T038: Suggestion swaps and canonical figures

Run: RUN-2026-12-02-T038-BUILD

## Summary

- `domain/suggestions.py`: `place` now takes a `SuggestionFit` (resolved names with weights, and the
  meals it suits) and the resolved names of every recipe. It fills the first allowed empty slot whose
  meal fits, else swaps the allowed, meal-fitting cooked slot with the highest `reuse_score`
  (library-wide `name_weights` plus the suggestion's), only when strictly higher than the current
  plan's score; ties go to the earlier slot; otherwise `none`. `union_keys` and `placement_fits` are
  unchanged.
- `services/classification.py`: `SuggestionLabels` and `ClassificationService.classify_suggestion`
  (one recipe request plus one request for keys with no stored label; only ingredient labels are
  stored; never raises; no request without a linked provider).
- `services/suggestion.py`: takes optional `classification`; resolves the library and each
  suggestion through stored labels (`resolve`); classifies each scraped suggestion before placement;
  drops not-a-meal and fits-no-plan-meal suggestions; an unclassifiable suggestion fits every meal.
  The old "shares no key with the plan, so drop" rule is removed (AT-025 requires an extra option).
- `web/deps.py` wires `ClassificationService` into `SuggestionService`.
- No template, CSS, route or migration change. Summary bar, chips and card text already resolved
  names in `PlanService.get`; a mixed classified/unclassified unit test confirms planner, insights
  and swap scoring agree.
- Assumptions: the classify request id is the constant `web` (FakeClassifier matches by name, no
  collision seen). Approving a placed suggestion is not newly refused on meal fit (plan Decisions).
- Follow-up: classification is one request per scraped suggestion; batching is possible later.
- CI: no change. Standards Additions: none.

## Files Changed

- src/mealie_manager/domain/suggestions.py
- src/mealie_manager/services/classification.py
- src/mealie_manager/services/suggestion.py
- src/mealie_manager/web/deps.py
- tests/unit/test_suggestions.py (rewritten to the reuse rule, plus mixed-plan consistency test)
- tests/integration/test_classification_service.py (classify_suggestion cases)
- tests/integration/test_suggestion_service.py (overlap-drop tests now expect an extra option; swap
  tests use two cooked recipes; classification cases)
- tests/integration/test_plan_discovery_routes.py (swap row needs a two-recipe plan)
- tests/acceptance/test_f24_reuse_suggestions.py, tests/acceptance/test_f27_classification.py
  (skip markers removed, now-unused `pytest` import removed)
- factory/backlog/acceptance.toml (AT-025, AT-028 enabled)

## Validation Evidence

- `factory/validate lint`: PASS (ruff check and format, 199 files).
- `factory/validate typecheck`: PASS (mypy strict, 194 source files).
- `factory/validate all`: PASS (3/3): lint, typecheck, test with 1448 passed, 18 skipped
  (contract, no MEALIE_TEST_URL), 3 deselected.
- Focused: `uv run pytest tests/unit/test_suggestions.py` 28 passed; `tests/acceptance` 186 passed
  (includes AT-010 to AT-018 unchanged); `tests/browser` 8 passed;
  `tests/integration/test_planner_performance.py` 2 passed.
- Earlier unchanged acceptance tests did not contradict the new rule.

## Acceptance Tests Enabled

- AT-025: `tests/acceptance/test_f24_reuse_suggestions.py` (5 tests), `enabled = true`.
- AT-028: `tests/acceptance/test_f27_classification.py` (9 tests... file's tests all enabled),
  `enabled = true`.
