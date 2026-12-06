# QA Review — T063: Drop web recipes for dishes the library already has

Task: T063
Run: RUN-2026-12-06-T063-QA
Date: 2026-12-06

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

- AT-055, seven tests in `tests/acceptance/test_f54_same_dish.py`: skip markers removed, assertions
  unchanged (diff shows only marker and unused import removal). All pass in `factory/validate all`
  (1902 passed, 22 skipped: contract and the pending `test_f55_*`). Met.
- Earlier acceptance tests unchanged, AT-044 included: the diff touches no other acceptance file, and
  `find_recipe_urls`, `RecipeUrlFinder` and `build_prompt` are not changed. Met.
- Normal form (`domain/dishes.py`): trim, lower-case, space-collapse, 1 to 80 printable, else None.
  Met; unit tests in `tests/unit/test_dishes.py`.
- Prompt and strict parser (`clients/llm/base.py`): prompt covers regional variants, "easy/classic/best",
  titles as data, and the JSON shape. The parser drops unknown or repeated ids and bad values, and raises
  `LlmUnavailableError` without a `dishes` list. Met.
- Storage and staleness: `recipe_dish_names` is keyed by `mealie_id`. A recipe needs a name when it has
  no row or `source_updated` differs from `date_updated`. `delete_missing_recipes` purges both tables.
  "Nothing pending" includes dish names. Met.
- Batches of 50, split on cut-off, commit per request, end at the first failure after recipes and keys,
  and the failure gives `CLASSIFY_FAILED` and the plan flag (`planning.py` ORs `dishes_failed` into
  `classification_failed`). Met.
- Web titles: one request per surviving preview after the test scrape and before `_fit`; not stored;
  dropped before store or auto-import; the URL stays in `run.seen`. A name joins the run set after a
  non-FAILED import. Find more uses stored names via `labels()` and requests no library classification.
  Met.
- Failure handling: `name_dish` returns `failed` only for an `LlmError` or an unbuildable classifier. It
  logs step `dishes`, and `mark_classification_failed` sets only that flag and commits at once. A
  left-out title gives no flag. Met.
- No write across a request: `_dish_batch` commits per request, and `_dish` commits before the next call.
  Met.
- Migration `0012` with a migration test: met. Adapter `respx` tests for all three adapters: met.
- `factory/validate all`: reproduced, PASS 3/3 (lint, typecheck, test).

No mockup is named by the task, so no screen comparison. No `.github/workflows` change. Existing tests
that were edited (`test_classification_plan.py`, `test_classification_service.py`) were updated for the
new "dishes" request kind and are not acceptance tests. The new tests use the shared `FakeClassifier`,
with no private stand-ins of internal interfaces.

## Correctness Pass Findings

1. Omitted or invalid recipes re-listed every run (`classification.py:233`): confirmed as behaviour, but it
   is the plan's accepted risk and costs one batch. Non-blocking, Low.
2. A web suggestion stored for review does not add its dish to `run.dish_names`: this matches ADR-020,
   which adds names only after a successful import. Spec question, resolved in the decision log. Non-blocking.
3. One `_dish` request per preview, with no stop after a failure: this matches ADR-020 ("after the test
   scrape, before meal fit") and the plan's recorded decision. Spec question, in the decision log.
   Non-blocking, Low.
4. A dish-only failure shows the "could not sort recipes" notice: ADR-020 and AT-055 require the same
   notice and flag. The flag is overwritten by `set_classification_failed` only at plan creation, before
   any web-title check. Rejected.
5. The failure message does not name its step, and a changed recipe loses its stored name until it is
   re-named: both follow the specified shared notice and the same staleness rule as meal fit. Spec
   question, in the decision log. Non-blocking.
6. Normalisation without accent or punctuation folding: ADR-020 specifies exactly trim, lower-case and
   collapse spaces. Spec question, in the decision log. Non-blocking.
7. A title omitted from the reply gives no log: ADR-023 says no flag or notice. Logging is not specified.
   Non-blocking, Low.

## Issues

No blocking issues.

1. (Low, non-blocking) Omitted recipes are asked for again on every run. This does not break a criterion
   and is an accepted risk.
2. (Low, non-blocking) With a provider outage, every surviving preview makes a failing request. The run is
   bounded by `MAX_SEARCH_REQUESTS`, and the plan accepted it.
3. (Low, non-blocking) A same-dish pair of pages that are both stored for review, not imported, can both be
   suggested in one run. ADR-020 limits the run set to imports.
4. (Low, non-blocking) A left-out web title leaves no debug log.

## Test Coverage Review

Each criterion has a test that fails without the change: unit tests for normalisation, the parser, the
prompt and the fake; `respx` tests for the three adapters; migration tests; service tests for staleness,
purge, batching, splitting, failure and flags; suggestion-service tests for drops, auto-import names and
READBACK_FAILED; and the seven acceptance tests. No acceptance assertion of an earlier active test was
weakened.

## Follow-ups

Candidate task (one): refine dish-name handling, which needs an ADR amendment first. Stop dish-name
requests after the first failure in a run. Add the stored-for-review suggestion's dish to the run set.
Log a title the reply leaves out. Consider accent and punctuation folding in `normalise_dish`.
