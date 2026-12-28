# Build Record — T088: Tell the web search the preferences and meals, and drop bad matches

Run: RUN-2026-12-29-T088-BUILD

## Summary

Implemented the plan's six slices.

- The web search now states the plan's meals and ticked preferences (`prefer` on the finder, two
  optional prompt lines, all three adapters).
- Test-scrape previews carry nutrition. Each preview gets levels (Mealie's figure first, then the
  AI's, from the existing `classify_suggestion` request).
- A preview at the wrong end of any ticked preference is neither stored nor imported; its URL is
  excluded from later searches and the shortfall is asked for again.
- Known levels are stored in `suggestions.levels` (revision `0014`).
- The live Make plan smoke test reports, as a warning, how many previews carried nutrition.

Commit: `99b1fe6`.

## Files Changed

Source (`src/mealie_manager/`):

- `domain/models.py` (`ScrapePreview.nutrition`), `domain/levels.py` (`poorly_matches`,
  `level_record`)
- `clients/mealie.py`, `clients/llm/{base,anthropic,openai,gemini}.py`
- `db/models.py`, `db/repositories.py`, `db/migrations/versions/0014_suggestion_levels.py` (new)
- `services/classification.py`, `services/suggestion.py`

Tests:

- `tests/fakes/fake_llm.py`
- `tests/unit/{test_levels,test_mealie_client_scrape,test_finder_mixin,test_llm_prompt}.py`
- `tests/integration/{test_llm_anthropic,test_llm_openai,test_llm_gemini,test_migrations,test_suggestion_service}.py`
- `tests/smoke/test_plan_run.py`

In `test_migrations.py` the head assertions moved from `0013` to `0014`, and `levels` was added to
the expected `suggestions` columns. No existing search test was edited otherwise.

## Validation Evidence

- `factory/validate all` (first round): lint FAIL (ruff B028, no `stacklevel` on the smoke test's
  `warnings.warn`); typecheck PASS; test PASS (2254 passed, 61 skipped, 12 deselected).
- `factory/validate all` (second round, after adding `stacklevel=1`): RESULT PASS (3/3).
  - lint PASS (294 files formatted)
  - typecheck PASS (mypy, 288 source files)
  - test PASS (2254 passed, 61 skipped, 12 deselected, 11 warnings)

Not run: the smoke test (deselected; it makes real, billed calls and is run by hand), so whether
real Mealie previews carry nutrition is still unknown. Contract tests skipped (`MEALIE_TEST_URL`
not set).

## Acceptance Tests Enabled

None. The plan turns on no PRD acceptance tests; AT-081
(`tests/acceptance/test_f80_web_preferences.py`) stays skipped until T089 and was not touched.

## Assumptions and Follow-ups

- Run the live smoke test by hand to see whether real previews carry nutrition (ADR-030).
- `factory/decisions.md` (modified before this pass) and `factory/work/T088/` are not part of the
  code commit.
- T087 is not on this branch and nothing here depends on it.

## Standards Additions

None. The fake's new names (`FakeUrlFinder.prefer`, `FinderCall.preferences`, `FinderCall.meals`)
are already listed in the testing standard.
