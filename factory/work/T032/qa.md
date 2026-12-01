# T032 QA: Single provider and app-chosen model

Run: RUN-2026-12-01-T032-QA. Base `ebbd259902610fadd29ff6b29bf2d0ba472e126e`, build commit `e6cba4b`.
Inputs: task file, `factory/work/T032/plan.md`, `factory/work/T032/build.md`, `git diff ebbd259..HEAD`,
ADR-011, ADR-013, PRD 003 (C3, C7, N1, C8), pending AT-021/AT-022 files, `factory/decisions.md`.

## Verdict

**Pass With Minor Issues**

Every acceptance criterion is met with evidence. `factory/validate all` reproduces green. There are no
blocking issues. One Medium issue needs fixing before T033 enables AT-022: the `provider-model`
element's text is `Model: m1`, not `m1`. The five correctness-pass findings are resolved below: two
spec questions, two Low, and one rejected.

## Acceptance Criteria Review

| # | Criterion (task file) | Result | Evidence |
|---|---|---|---|
| 1 | AT-027 enabled (`skip` markers removed, nothing else changed) and passes | Met | `tests/acceptance/test_f26_model_errors.py` diff: only the two `@pytest.mark.skip` lines and the now-unused `import pytest` are removed (ruff needs the import gone). Bodies and assertions are unchanged. `acceptance.toml` AT-027 `enabled = true`. Both tests pass in the reproduced run. |
| 2 | Unchanged AT-009 tests and AT-010 to AT-013, AT-015, AT-016, AT-018 pass; only the two superseded AT-009 tests removed | Met | `test_f02_edited_model_is_used_for_searches` and `test_f02_active_provider_is_the_one_used` are deleted. AT-009 is `status = "superseded"`, `superseded_by = "AT-021"` in the registry, and the increment-3 state lists AT-009 as superseded. In the four remaining f02 tests only the `"model": ""` form field leaves the POST data; their assertions are unchanged. No other acceptance file is touched apart from `helpers.py` (support code, the `link_provider` contract the task asks for). Full suite passes. |
| 3 | Migration upgrades a 0006 DB (two providers, one active), keeps only the active one with `chosen_model` NULL; a fresh DB matches the models | Met | `test_0007_keeps_only_the_active_provider_with_no_chosen_model` (also checks `active_provider` and `model` are dropped), `test_0007_keeps_a_lone_provider_when_none_is_active`, `test_0007_drops_all_providers_when_several_and_none_active`, `test_0007_keeps_the_settings_row_constraints` (single-row CHECK and `no_repeat_days` default survive the batch rebuild). `EXPECTED` columns are updated and the existing no-autogenerate-diff test passes. |
| 4 | Unit tests for `pick_model`; respx-style tests for each adapter's `list_models` and the 404 mapping | Met | `tests/unit/test_pick_model.py` covers first wins, second only, none, empty, order irrelevant and exact match. Each of `test_llm_anthropic/openai/gemini.py` has `list_models` (one request; Gemini strips `models/`), list 404 staying `returned an error (404)`, search 404 giving `LlmModelNotFoundError` with exact text and no key or body, and search without a model failing with no request. 500/429/400 stay `returned an error (<status>)`. |
| 5 | A second provider cannot be linked while one exists (service test) | Met | `test_second_provider_is_refused_and_the_first_is_unchanged` (service). `test_second_provider_is_refused_with_422` (route: 422, `error-provider` text, row unchanged). |
| 6 | No model field in settings; the chosen model shows in `provider-model` | Met, with Issue 1 | `test_settings_page_lists_every_provider_unlinked_without_model_or_active_fields` checks for no `model`/`chosen_model`/`active` input or select and no "Make active". The template has no Model field. `provider-model` holds the chosen model on Test, Save and reload (`test_valid_key_shows_valid_and_the_model_and_writes_nothing`, `test_save_stores_key_and_the_chosen_model`). Its text is `Model: m1`, though; see Issue 1. |
| 7 | `factory/validate all` passes | Met | Reproduced: lint PASS (183 files), mypy strict PASS (178 files), pytest 1129 passed, 103 skipped, 3 deselected. Matches `build.md`. |

Plan criteria beyond the task's:
- The status reads exactly `Valid` (`test_f02_valid_key_shows_valid`, route test).
- `/settings/providers/active` gives 404/405 (`test_active_provider_route_is_gone`).
- A stray `model` field is ignored.
- With no preferred model available, Test and Save show the N1 text and store nothing.
- A blank key on re-save keeps the stored ciphertext and picks again.
- The first-use pick stores the model (`test_finder_picks_and_stores_a_model_when_it_is_null`).
- A failed first-use pick still gives a plan, with the error in `discovery-status` (`test_failed_first_use_pick_still_gives_a_plan_with_the_error_status`).
- With a provider linked, only its section renders.

All are met.

Design mockup check: the task names no mockup in `factory/design/screens/`, so `factory/validate screens` doesn't apply. The card design is T034.

CI: `git diff ebbd259..HEAD -- .github/` is empty, so there was nothing to check.

Standards and design:
- Imports point downward. `pick_model` is pure and sits in `clients/llm/base.py`, as the plan decided.
- Messages live in `messages.py`. Secrets are never rendered (`test_saved_key_is_masked_everywhere` also checks the logs).
- There is one Alembic revision. ORM models match the migration.
- No hard-coded colours were added and the template change adds no CSS.
- `PREFERRED_MODELS` is the single source and the smoke test reads it.

## Correctness Pass Findings

| # | Finding | Resolution |
|---|---|---|
| 1 | `providers.py:173` (important): a stored `chosen_model` is never re-picked. If the provider retires it, every discovery fails with "doesn't offer the model" until the user re-saves. Suggests clearing and re-picking once on `LlmModelNotFoundError`. | **Spec question, non-blocking (Issue 2).** PRD 003 N1 says: "If a stored model later stops working (404, see C7), removing and re-adding the provider picks again." C7 asks for exactly the clear message the code shows, and AT-027 test 2 asserts it. The plan also lets the user re-save the linked provider with a blank key, which picks again without retyping it (`test_blank_key_keeps_the_stored_key_and_picks_the_model_again`). Auto re-pick would be a PRD change. |
| 2 | `0007_...py:22` (important): when `active_provider` is NULL, or names a missing row, and 2+ rows exist, the upgrade deletes all keys. | **Spec question, non-blocking (Issue 3).** ADR-011 (binding): "keeps the row for the old `active_provider` (and a lone row when none was active), deletes all other `llm_providers` rows". Its Consequences say "Deleting non-active provider keys on upgrade is destructive but stated in the PRD". The T032 plan decision records the several-rows, none-active case, and a migration test covers it. The code matches. `provider IS NOT NULL` deletes every row when `active` is NULL, which is intended. |
| 3 | `providers.py:118` (nit): the one-provider rule is enforced only in `save()`; `_linked_row` takes `rows[0]` if there are several rows. | **Confirmed, Low (Issue 4).** Normal use can't reach this: the migration leaves at most one row, and `save()` refuses a second. The only path is two overlapping Saves of different providers (check, then insert, with no DB constraint). One admin, one worker. ADR-011 puts the rule in the service, not the schema. |
| 4 | `openai.py:38` (nit): the model is chosen only by presence in the list, may not support web search, and `PREFERRED_MODELS` names are unverified guesses. | **Rejected.** ADR-011 specifies exactly this algorithm: presence in `list_models()`, then `pick_model`. Web-search support is a property of the build-time list, and ADR-011 and the task assign confirming the real names to T039's live smoke test. `build.md` and the plan Risks record the names as unverified, and the smoke test now reads `PREFERRED_MODELS` and asserts a pick. Not a T032 defect. |
| 5 | `suggestion.py:139` (nit): `discover` builds the whole `_start` run before knowing whether a finder exists; the unreadable-key case returns no message. | **Confirmed, Low (Issue 5).** With a linked row whose key can't be decrypted, `_start` does a local DB and cache read and then gets no finder. This is not a regression: before T032, `active_finder()` also returned None for an unreadable key and showed no status. `_start` makes no network or Mealie call (it reads the cached library), so the cost is small. The settings page already shows `STORED_KEY_UNREADABLE`. |

## Issues

No blocking issues.

1. **Medium (non-blocking): `provider-model` text is `Model: <name>`, not the bare model name.**
   `src/mealie_manager/web/templates/partials/provider_section.html:20` renders
   `<p class="hint" data-testid="provider-model">Model: {{ provider.model }}</p>`. This doesn't match:
   - the plan's own recorded decision: "the test id means 'the chosen model', so it must not hold other text";
   - ADR-013: "`provider-model` (the chosen model ...)";
   - the pending AT-022, `tests/acceptance/test_f21_model_choice.py:41,42,58`, which asserts `text("provider-model") == "m1"` / `"m2"`.

   The integration tests lock in the prefix (`test_provider_routes.py:102,172,174` assert `"Model: m1"`/`"Model: o1"`).

   Why it doesn't block: no active acceptance test fails, and task criterion 6 ("the chosen model shows in `provider-model`") holds. But T033 can't enable AT-022 unchanged until the label moves outside the test-id element (for example `Model: <span data-testid="provider-model">m1</span>`) and those three integration assertions are updated. T033, which owns AT-022, should take this.

2. **Spec question (non-blocking): no automatic re-pick after a model 404** (correctness finding 1). Per PRD N1, the user removes and re-adds the provider, or re-saves it. A self-healing re-pick would need a PRD/ADR-011 change.

3. **Spec question (non-blocking): the upgrade deletes all provider rows when several exist and none (or a missing one) is active** (correctness finding 2). It matches ADR-011 and the T032 plan decision.

4. **Low (non-blocking): the one-provider invariant is check-then-insert only** (correctness finding 3). Two concurrent Saves of different providers could leave two rows. `_linked_row` would then pick the first alphabetically, and Save would refuse both until one is removed. Outside normal use, and the single-admin, single-worker app makes it unlikely.

5. **Low (non-blocking): an unreadable stored key gives a silent discovery** (correctness finding 5). There is no `discovery-status` text and no AI-disabled notice (because `linked_name()` is not None). Same outcome as before T032. The settings page explains it.

## Test Coverage Review

Each criterion has a test that would fail without the change:

- **AT-027:** both tests fail on the base, which has no `model_missing` and no `LlmModelNotFoundError`, and searches used `claude-sonnet-4-5` rather than `m1`.
- **`pick_model`:** new unit tests (6) plus the message test.
- **Adapters:** for each of the three, `list_models` returns ids in one request, a list 404 stays generic, a search 404 is a missing model, and search without a model makes no request. The old `404` parametrisation of `test_error_statuses_are_unavailable` is correctly removed, since 404 on search now maps to the new error; this is a planned behaviour change, not a weakened assertion.
- **Migration:** three upgrade-path tests plus a constraint-survival test, all from a real 0006 database. The no-diff and FK checks are kept.
- **Service:** test and save pick; none available stores nothing; a rejected key at save stores nothing; a blank key keeps the ciphertext and re-picks; the second provider is refused; delete unlinks and allows another; `finder()` picks and stores on NULL; a failed pick raises and stores nothing; an unreadable key gives None.
- **Routes:**
  - auth redirect and unknown-provider 404 for every provider route;
  - `/active` gone;
  - no model or active fields;
  - Valid with `provider-model`;
  - 422 on a missing key and on a second provider;
  - stray `model` ignored;
  - only the linked section shown;
  - the NULL-model hint;
  - masking (including logs) and HTMX partials.
- **Discovery wiring:** a first-use pick failure gives a 200 plan with the status text.
- **Browser:** the `test_suggestions.py` flow drops "Make active" and asserts `provider-model` contains `m1`. It passed in the reproduced run.
- **Smoke:** reads `PREFERRED_MODELS`, lists, picks and searches with the pick. It is deselected in CI by design. The layout allow-list adds `clients.llm.base` only.

Gaps (non-blocking):
- No test that `delete` of a linked provider followed by `link` of another works end to end through the routes. The service test `test_delete_unlinks_and_allows_another_provider` covers the logic.
- No test pins `provider-model` to the bare model name. That is how Issue 1 slipped past.

Contract check: the only acceptance assertions that changed belong to the superseded AT-009, and the only removed tests are the two named in the task. No active acceptance test's assertions were weakened.

Checks not run: contract tests (no `MEALIE_TEST_URL`) and smoke tests (no keys). No criterion of this task depends on them.

## Follow-ups

**Candidate follow-up task: "Provider model display and single-provider hardening"** (or fold item 1 into T033):

1. Move the `Model:` label outside `data-testid="provider-model"` so the element holds only the model name. Update the three integration assertions in `tests/integration/test_provider_routes.py`. Required before AT-022 is enabled (Issue 1).
2. Optionally enforce the one-provider rule in the schema (for example a single-row guard), or serialise Save, so concurrent links can't create two rows (Issue 4).
3. Show a `discovery-status` message when the linked provider's stored key is unreadable, rather than a silent no-op (Issue 5).

## Decisions to record

These resolutions belong in `factory/decisions.md` under "T032 QA (RUN-2026-12-01-T032-QA)". See the
final response for why they were not appended directly.

- T032 (RUN-2026-12-01-T032-QA): No automatic re-pick after a model 404 is per PRD 003 N1 ("removing and re-adding the provider picks again"); re-saving the linked provider with a blank key also re-picks. Spec question, non-blocking; auto re-pick needs a PRD/ADR-011 change.
- T032 (RUN-2026-12-01-T032-QA): Migration 0007 deleting every provider row when several exist and none (or a missing one) is active matches ADR-011 and the T032 plan decision. Spec question, non-blocking.
- T032 (RUN-2026-12-01-T032-QA): `provider-model` renders `Model: <name>`, which contradicts the plan decision ("must not hold other text"), ADR-013 and pending AT-022 (`== "m1"`). Non-blocking for T032; T033 must move the label outside the test-id element and update the three `"Model: ..."` integration assertions before enabling AT-022.
- T032 (RUN-2026-12-01-T032-QA): Unverified `PREFERRED_MODELS` names and the presence-only pick follow ADR-011; T039's smoke test confirms them. The correctness-pass finding is rejected for T032.
