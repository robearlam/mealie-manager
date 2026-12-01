# T033 QA Review: AI classification

Run: RUN-2026-12-01-T033-QA. Base `a51716406c9faf46579f3d1bfd8bf4522f0a81d6`.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint pass, typecheck pass, 1222 passed, 99 skipped, 3 deselected. No blocking issues. Contract tests did not run (no `MEALIE_TEST_URL`); no criterion depends on them.

## Acceptance Criteria Review

- AT-022 passes: four tests enabled (only skip lines and the unused import removed), `acceptance.toml` AT-022 `enabled = true`; assertions unchanged. Met.
- `Model:` label outside the element: `provider_section.html` now `Model: <span data-testid="provider-model">`; the three integration assertions updated. Met.
- One recipe request for 10 recipes, none on second Generate: `test_classification_plan.py` / `test_classification_service.py`. Met.
- Ingredient keys requested once; new recipe sends only its new keys: `_run` uses the sorted union minus known keys. Met.
- Mealie edit re-requests only that recipe: pending test is `source_updated != date_updated`. Met.
- Batch limits 50 / 200, one request per batch: `_batches` and constants. Met.
- Classifier error gives 200 plan, exact notice, flag set, nothing stored for the failed batch, regenerate clears it, success shows none: `_run` returns False before upsert; flag set on create and regenerate; notice in `plan_grid.html`. Met.
- Hostile reply stores labels only: parsers return domain types and drop extra fields and unknown ids; tests check every table, plan page and `/settings`. Met.
- No provider: `classify()` returns early on `linked_name() is None`. The only SQL touching the tables then is the purge DELETE in `refresh`, which never reads. Removal keeps rows; relink re-requests nothing cached. Met.
- Purge of rows for recipes missing from Mealie on refresh. Met (`library.py`, test added).
- Parser rules (LlmUnavailableError on no list, drops, 80 chars, printable, real bool): checked in `base.py`, covered by `test_llm_classification_parser.py`. Met.
- `factory/validate all` passes. Met.

AT-028 (`test_f27_classification.py`) is untouched and still pending for T038, as planned.

Design and standards: no new route or migration; imports point downward; only `LlmError` is caught, no `except Exception`; only labels and the chosen model are stored. The classifier shares the finder's adapter object. No `.github/` change.

## Correctness Pass Findings

1. Inline serial classification, up to 60 s per batch, on the plan request: confirmed as behaviour, rejected as a defect. The plan's Risks section names and accepts it: batch sizes are fixed by the task, the run stops at the first error, and the cache makes later runs free. Non-blocking (Medium).
2. Omitted or invalid labels stay pending and are re-requested every plan, with `failed` unset: confirmed. Build recorded it as accepted, and the plan says "a dropped entry just means unclassified". Spec question, non-blocking (Medium). The example `'salt  (fine)'` depends on finding 3.
3. `_collapse` in prompts while parsers match original keys: confirmed in code. Keys come from `ingredient_key` normalisation and recipe ids are UUIDs, so whitespace runs are outside normal use. Non-blocking (Low). Fix: collapse in the parser's wanted set, or stop collapsing keys in the prompt.
4. `failed` set when the stored key is unreadable or no factory exists: confirmed, and it matches the plan's recorded decision ("an unreadable stored key also gives failed=True"). Spec question, non-blocking.
5. `delete_missing_recipes` uses `not_in(set(keep_ids))`: the same pattern as the existing `RecipeCacheRepository.delete_missing`. Pre-existing pattern, non-blocking (Low).
6. `classify_text` relies on `getattr(request.state, "ai_provider_name", None)`: confirmed that a plan route without `set_ai_enabled` would silently drop the notice. Every current plan route carries it (tests show the notice on create, regenerate and the partial). Non-blocking (Low).

Build's `data-testid="provider-picker"` bridge: acceptable. AT-022 test 3 needs it, it appears only while no provider is linked, it is commented in the template, and ADR-013 already lists the testid. T034 owns the real add form and must remove the bridge.

## Issues

No blocking issues.

- Medium, non-blocking: first-run classification is inline and serial on the plan request (carry-forward 1). Accepted risk in the plan.
- Medium, non-blocking: omitted or invalid labels are re-requested on every plan and show no notice (carry-forward 2).
- Low, non-blocking: prompt `_collapse` and parser key matching disagree for keys with whitespace runs (carry-forward 3).
- Low, non-blocking: `provider-picker` testid is a temporary bridge; T034 must replace it.
- Low, non-blocking: `delete_missing_recipes` and `delete_missing` use `not_in` over all ids (pre-existing pattern).
- Low, non-blocking: notice depends on `set_ai_enabled` running for the route (carry-forward 6).

Decisions to record in `factory/decisions.md` (the QA role's Edit tool was unavailable and the file is too large to rewrite safely, so the orchestrator should append these):

- T033 (RUN-2026-12-01-T033-QA): Inline serial classification and re-requesting omitted or invalid labels without setting `failed` follow the plan's Risks and Build assumptions. Spec questions, non-blocking.
- T033 (RUN-2026-12-01-T033-QA): An unreadable stored key setting `failed` is the plan's recorded decision. Kept.
- T033 (RUN-2026-12-01-T033-QA): `data-testid="provider-picker"` on the providers panel while none is linked is an acceptable bridge for AT-022; T034 must move it to the real add form.

## Test Coverage Review

Each criterion has a test that fails without the change: parser unit tests (hostile, bounds, types), three adapter test files (one request, chosen model, no tools, 404, 500, unparseable), service integration tests (batching 50/200, cache, updated-time, failure, no provider with statement log, removal and relink, hostile across every table), plan route tests (notice present, absent, cleared by regenerate), the library purge test, and the enabled AT-022. `FakeClassifier` runs the real parsers. Earlier acceptance contract unchanged: only the four skip lines of AT-022 were removed from `test_f21_model_choice.py`, with no assertion changed. No gap found.

## Follow-ups

Candidate follow-up task: harden classification on the plan path. (a) Collapse keys consistently between prompt and parser; (b) stop re-requesting omitted or invalid labels every plan, or surface them; (c) consider chunked or background classification for very large first runs; (d) chunk the `not_in` deletes; (e) remove the `provider-picker` bridge when T034 lands.
