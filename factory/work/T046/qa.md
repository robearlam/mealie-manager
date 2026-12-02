# T046 QA Review — Classification batches, failure message and logging

Run: RUN-2026-12-02-T046-QA
Base: `6e4a6ade7bc8bae2d7b3fc66cba28ea3a32c4f75`, head: `86bb625`

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` passed when re-run (3/3; 1575 passed, 27 skipped,
9 deselected). Two checks were not run and are not counted as passed: the visual check of the new
notice (plan criterion 12) and the live provider smoke tests.

## Acceptance Criteria Review

| Criterion | Result | Evidence |
|---|---|---|
| AT-036 enabled and passes; AT-028 unchanged | Met | Only the three skip markers were removed from `test_f35_ingredient_batches.py`; `acceptance.toml` has `enabled = true`; AT-028's file is not in the diff; suite passes. |
| A single item still cut off fails its step and does not loop (plan AC3) | Met | `_split_on_cut_off` re-raises at one item. Tests cover 1 ingredient (1 request), 8 ingredients (4 requests) and 1 recipe (1 request). |
| A recipe-step failure ends the run and shows only today's message (plan AC7) | Met | `_run` returns at the first `LlmError`; `_classify_text` shows one message. The later-batch test asserts no ingredient request; AT-028 passes. |
| Screen matches its mockup at desktop and phone width (plan AC12) | Visual check not run; static evidence only | `factory/validate screens` fails with "not configured in factory.toml". No template or CSS changed; the text goes into the existing `<p role="status" data-testid="classify-notice">`, styled by `[role="status"]` in `app.css`. `plan-review.png` shows no classification notice. Rendered appearance and wrapping of the longer text were not viewed at either width. |
| `factory/validate all` passes (plan AC13) | Met | Re-run in this round. Contract tests skipped (`MEALIE_TEST_URL` unset). |
| Adapters raise `LlmTruncatedError` before parsing (plan AC1) | Met against mocks | Each check sits in `_complete_text` before the text is read. Mock-transport tests send valid JSON with the cut-off signal for both methods. Live signals not proven. |
| Cut-off batches and suggestion keys are halved; each piece stored and committed (plan AC2) | Met | Recipe, ingredient and suggestion paths all use `_split_on_cut_off`; each leaf upserts and commits. |
| `INGREDIENT_BATCH_SIZE == 80`, recipes 50 (plan AC4) | Met | Constant and `test_81_keys_give_two_ingredient_requests`. |
| 359 keys labelled, no notice, no later ingredient request (plan AC5) | Met | AT-036 at limits 100 and 25. |
| Ingredient failure message on create and regenerate, plan still filled (plan AC6) | Met | Wording matches PRD 005 C3. AT-036 covers create; `test_classification_plan.py` covers regenerate. |
| Flag persists and a working Regenerate clears it (plan AC8) | Met | `set_classification_failed` writes both flags; the integration test checks reload and clearing. |
| One warning per failure with no secret or reply text (plan AC9) | Met | `_log_failure` passes only provider id, model, step and error class name. No logging configuration disables the logger (Alembic `env.py` leaves logging alone). |
| Suggestion failure logged, silent in the UI (plan AC10) | Met | `classify_suggestion` logs and still returns labels without raising. |
| Revision `0009`, existing plans survive (plan AC11) | Met | Migration and ORM match; `test_0009_...` and the autogenerate-diff test pass. |

Design and standards: the change follows the plan's file table, design and approach. No route or
`.github/` change. No write transaction is held across a provider request. The edits to earlier
integration tests (`.failed` split into two flags, batch size 200 to 80) follow ADR-016 and do not
weaken assertions.

## Correctness Pass Findings

| Finding | Resolution |
|---|---|
| `services/classification.py:56`: a single recipe or key still cut off ends the whole run, and later runs stop at the same place. | Behaviour confirmed from the code. It is what ADR-016 and the plan decided ("a single item still cut off is a failure of that step"; "the run still ends at the first failure"). PRD 005 C3 asks for splitting down to a single key and does not say to skip a key that still fails. Spec question, non-blocking (issue 1). |
| `clients/llm/anthropic.py:106`: `model_context_window_exceeded` is not treated as a cut-off. | The installed SDK does list that stop reason, so the fact is correct. ADR-016 names `max_tokens` only. Requests of at most 50 recipes or 80 keys are not expected to fill a context window in normal use. Spec question, non-blocking (issue 2). |

## Issues

Blocking: none.

Non-blocking:

1. **Low (spec question)** — `src/mealie_manager/services/classification.py:56`: one item that is
   always cut off stops every later item from being requested on every run. It doesn't block
   because ADR-016 decided it, the failure is shown and logged, and it needs a model that cannot
   answer even a one-item request. Resolution: keep as decided.
2. **Low (spec question)** — `src/mealie_manager/clients/llm/anthropic.py:106`:
   `model_context_window_exceeded` would fail the step without halving. It doesn't block because
   ADR-016 names only `max_tokens` and the case is outside normal use. Resolution: keep as decided.

The resolutions are **not yet in `factory/decisions.md`**: no Edit tool was available in this QA
run, and the whole log was not rewritten to add two entries. Lines to append:

```
## T046 QA (RUN-2026-12-02-T046-QA)

- T046 (RUN-2026-12-02-T046-QA): A single item still cut off keeps ending the run, although later items are then never requested — ADR-016 decided it (spec question, non-blocking).
- T046 (RUN-2026-12-02-T046-QA): Anthropic `model_context_window_exceeded` is not treated as a cut-off — ADR-016 names `max_tokens` only and our requests are small (spec question, non-blocking).
```

Checks not run:

- `factory/validate screens` (not configured): the visual part of plan criterion 12.
- Live provider smoke tests: whether each provider signals a cut-off as ADR-016 assumes (affects
  plan criteria 1 and 2, and AT-036 against a real library).

Notes for Ship (not code issues):

- `factory/decisions.md` (planning entries) and `factory/work/T046/` are not in Build's commit
  `86bb625`. They need to be committed with the task records.
- `factory/work/T046/review.md` is a copy of this review, written to the path in the dispatch
  prompt. This file, `qa.md`, is the one the stage check reads.

## Test Coverage Review

| Criterion | Test that would fail without the change |
|---|---|
| Cut-off detection | `test_a_cut_off_reply_raises_before_parsing` in all three adapter test files. |
| Splitting and storing | AT-036 (359 keys); service tests for ingredient, recipe and suggestion splits and for a stored half surviving a later failure. |
| Single item does not loop | `test_ingredients_still_cut_off_at_one_key_...`, `test_a_single_recipe_still_cut_off_...`. |
| Batch size 80 | `test_81_keys_give_two_ingredient_requests`. |
| Own message, persistence, clearing | AT-036; `test_an_ingredient_failure_persists_and_a_working_regenerate_clears_it`. |
| Recipe failure unchanged | Updated service assertions and AT-028 (guards existing behaviour). |
| Logging | AT-036; `test_a_failed_step_logs_one_warning_...`, `test_a_failed_suggestion_logs_both_steps`, the unreadable-key test, and the no-warning assertion on a successful split. |
| Migration | `test_0009_keeps_plans_and_adds_the_new_columns_empty`. |
| Mockup match | No automated test, and the visual check was not run. |

Small gap, not worth a task on its own: no test covers `providers.classifier()` raising `LlmError`
(as opposed to returning `None`).

## Follow-ups

No candidate follow-up task for the code. Issues 1 and 2 are recorded decisions; the live smoke
tests would show whether either matters in practice. Configuring `factory/validate screens` is a
factory setup matter for a person to decide.
