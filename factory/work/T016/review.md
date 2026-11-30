# T016 QA Review: Suggestion storage and placement

Run: RUN-2026-11-30-T016-QA. Base: 931d1bc..HEAD.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all pass (624 passed, 37 skipped; contract tests skip without `MEALIE_TEST_URL`, so no criterion depends on them). No blocking issues.

## Acceptance Criteria Review

1. `place` is pure: met. `domain/suggestions.py` imports only `collections.abc`, `dataclasses`, `datetime` and `domain.*` modules. `test_module_imports_only_stdlib_and_domain` checks this with `ast`.
2. Fill picks the first allowed empty slot, and an empty slot beats any swap: met. Lines 55-57 return before any swap search. Tests: one empty slot, empty beats a better swap, earlier of two empties, blocked earlier empty falls to the later one.
3. Swap needs a strictly lower count, ties go to the earlier slot, otherwise `none`: met. `count < best[0]` keeps the first of equal counts over date-ordered slots, and `best[0] < current` is strict. Tests: tie, later slot wins, equal gives none, higher gives none.
4. Variety blocking, leftovers never targeted, staples ignored, `no_repeat_days=0`: met. Both fill and swap draw from `allowed`, which is filtered by `swap_allowed`. Only EMPTY and RECIPE slots are targets. Staples go through `staple_set`. Tests for blocking, leftovers, staples, `n=0` with and without cooks, two-sided blocking, unsorted input and raw vs normalised staples all pass.
5. Every truth-table row has a named unit test: met in substance. Several rows share a test (staples rows 14/15, `n=0` rows 16/17), so not strictly one test per row. Each row's situation is asserted. Recorded as Low below.
6. Migration 0004: met. It matches ADR-004 and the ORM column for column. `EXPECTED` gains both tables. The existing no-drift test passes. `test_m1_saved_plan_survives_0004` upgrades M1 data (a saved plan and slot) and checks the rows survive and the version is `0004`.
7. Cascade and SET NULL: met. Tests: `test_deleting_the_plan_deletes_its_suggestions` and `test_deleting_the_target_slot_nulls_the_target`.
8. Repository round-trips: met. add, for_plan, get, set_status, delete_for_plan, and denied-URL add, check and clear are all tested.
9. `factory/validate all` passes: met (reproduced above).

## Correctness Pass Findings

1. `swap_allowed` own-cook self-block (suggestions.py:54): rejected as a defect, kept as a spec question. The plan defines `cooks` as "dates this recipe is already cooked" by the suggested recipe, and it is empty for a brand-new web recipe. The target slot's own recipe is not in `cooks` unless the caller puts it there. The docstring does not say who removes the own cook, so T017 must pass `cooks` accordingly. Non-blocking. Decision text is in Issues.
2. Swap ignores LEFTOVER source dependency (suggestions.py:54): confirmed behaviour, but it is the plan's recorded decision (Risks and Decisions: "swapping a leftover source is allowed; T018's recompute empties the orphaned leftover"). Spec question, non-blocking Medium.
3. `target_slot_id` SET NULL leaves placement fill/swap with a NULL target (models.py:94): confirmed as a possible state, and it follows the plan's deliberate decision (a suggestion must survive slot recreation). The task criterion 7 requires keeping the suggestion. Spec question, non-blocking Low. T018 must treat a fill/swap suggestion with a NULL target as unplaced.
4. `set_status` cannot clear `mealie_recipe_id`, and bulk UPDATE leaves stale objects (repositories.py:258): partly rejected. The "None = keep" behaviour is the plan's design, and nothing needs to clear the id. The staleness claim is wrong: `session.execute(update(Suggestion)...)` is ORM-enabled in SQLAlchemy 2 and synchronises loaded objects by default (`synchronize_session="auto"`). The existing test uses `expire_all()`, so it does not prove this. Low, non-blocking.
5. No unique `(plan_id, url)` and no `plan_id` index; raw URL key on `DeniedUrl` (migration 0004): confirmed as design choices. The plan records both (no unique constraint, and T018 normalises the URL). A `plan_id` index is a small gap. Non-blocking Low.
6. Bare `str` for status and placement in the repository: confirmed. It is typed looser than the new enums, and the plan's signature also uses `str`. Non-blocking Low.
7. `suggestion_keys` not normalised like staples (suggestions.py:50): rejected. Keys are ingredient keys that are already normalised by `domain/ingredients`. Only staples arrive raw, and those are normalised. If T017 passes raw strings, that is a T017 bug.

## Issues

No blocking issues.

Non-blocking:

- Low: the truth table is not covered with one named test per row (rows combined). Each row is still asserted, so it does not block.
- Low: `place` docstring does not state that `cooks` must exclude the target slot's own cook. A one-line fix, and T017 depends on it.
- Medium: swap may target a leftover source (finding 2). This is the plan's decision, and T018 recomputes the leftovers.
- Low: a fill/swap suggestion can end up with a NULL target (finding 3).
- Low: no index on `suggestions.plan_id` (finding 5).
- Low: repository `status` and `placement` params are `str` rather than the enums (finding 6).
- Low: `DeniedUrlRepository.clear` uses `# type: ignore[attr-defined]` for `rowcount`. It is justified inline.

Spec questions resolved (for `factory/decisions.md`; see Follow-ups for the reason it was not appended):

- T016 (RUN-2026-11-30-T016-QA): Findings 1 to 3 contradict recorded plan decisions (`cooks` is the caller's list of other cooks of the suggested recipe, leftover-source swaps are left to T018's recompute, SET NULL stays with its placement). Non-blocking. T017 and T018 must pass `cooks` without the target slot's own date and must treat a fill/swap suggestion with a NULL target as unplaced.

## Test Coverage Review

- Placement criteria 2 to 4: the unit tests would fail if the fill-before-swap order, the strict `<` comparison, the tie-break, the leftover exclusion or the variety filter were broken. Spot-checked arithmetic of the swap and blocked-best tests; the expectations are correct.
- Migration: schema, drift, M1-data survival and head version are covered. The FK-check test still passes.
- Repositories: a real temp SQLite is used, with cascade and SET NULL checked through the real FK pragmas.
- Gap (Low): no test shows a loaded `Suggestion` object seeing `set_status` without `expire_all()`. This is not a defect (see finding 4).
- No acceptance tests were due; F06 to F09 skip markers are untouched.

## Follow-ups

Candidate follow-up task (fold into T017/T018 prep): add a `place` docstring line on `cooks`, index `suggestions.plan_id`, type repository `status`/`placement` as the enums, and split the combined truth-table tests.

Note: the Edit tool was unavailable to this agent, so the decision line above could not be appended to `factory/decisions.md`. The orchestrator should append it.
