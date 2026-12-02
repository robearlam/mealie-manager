# T047 — Web suggestion target: build record

Run: RUN-2026-12-02-T047-BUILD
Commit: dd1ec77

## Summary

- `find_recipe_urls` and `build_prompt` take `exclude_urls`; the three adapters forward it.
- `SuggestionService.discover(plan_id, max_requests=1)` loops towards the target, excludes every URL
  seen, ends on an error with only that message, and adds "Found <n> of <target> web recipes" when
  more than one search is allowed and the target is not met.
- Each stored suggestion is committed at once, as is the delete after a failed auto-import.
- A web-search `LlmError` logs one warning (provider, model, `step=web_search`, error class).
- Create and Regenerate pass `MAX_SEARCH_REQUESTS` (3); Find more is unchanged.
- `FakeUrlFinder.replies` and `FinderCall.excluded_urls` added.
- No template, CSS, schema or CI change; no new dependency.

## Files Changed

- `src/mealie_manager/clients/llm/{base,anthropic,openai,gemini}.py`
- `src/mealie_manager/services/suggestion.py`, `services/providers.py` (`active_model()`)
- `src/mealie_manager/messages.py` (`DISCOVERY_SHORTFALL`)
- `src/mealie_manager/web/routes/pages.py`
- `tests/fakes/fake_llm.py`
- `tests/integration/test_suggestion_service.py` (new target, logging and lock tests; `Down` signature)
- `tests/integration/test_suggestion_routes.py` (Find more: one search, no shortfall)
- `tests/integration/test_plan_discovery_routes.py` (6 calls and the shortfall status)
- `tests/integration/test_llm_{anthropic,openai,gemini}.py`, `tests/unit/test_llm_prompt.py`,
  `tests/unit/test_fake_llm.py`
- `tests/acceptance/test_f34_suggestion_target.py` (skip markers and unused import removed)
- `factory/backlog/acceptance.toml`

## Validation Evidence

`factory/validate all`, first round, no fixes needed: RESULT PASS (3/3).

- lint (`ruff check`, `ruff format --check`): PASS, 215 files formatted
- typecheck (`mypy`): PASS, no issues in 210 source files
- test (`pytest`): PASS, 1550 passed, 31 skipped, 9 deselected, 3 warnings. Skips include the
  contract tests (`MEALIE_TEST_URL` not set).

AT-010, AT-012 and AT-013 files are unchanged and passed in this run.

Not run: `factory/validate screens`. No screenshot command or screenshot test was found in the
project (`factory.toml`, `tests/browser/`; see the T034 entry in `factory/decisions.md`), so none
was added and no screenshot was compared with `factory/design/screens/web-suggestions.png`. The
visual check at desktop and phone width (criterion 12) is left to QA, as in the plan. The change is
message text only, in the existing `discovery-status` element.

## Acceptance Tests Enabled

- AT-035 (`tests/acceptance/test_f34_suggestion_target.py`, four tests): enabled, passing.

## Assumptions and Follow-ups

- Whether a real model honours the excluded-page list is only provable live (smoke tests not run).
- A run can now make up to 3 searches while the request is still synchronous (overlay is T050).
- `factory/decisions.md` was already modified before this pass and was left out of the commit.

## Standards Additions

None.
