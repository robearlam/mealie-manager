# T024 notes

- Plan -> Build -> QA, no send-backs. Build commit e920a72; validate all passed (594 passed, 37 skipped).
- Correctness pass (/code-review medium): 7 findings (3 important, 4 nit). QA confirmed 1, 3, 4, 5, 6 as non-blocking; treated 2 as a spec question (plan accepts an additive list); rejected 7.
- Unverified: contract test for DELETE /api/households/mealplans/{id} skipped locally (no MEALIE_TEST_URL); CI against Mealie v2.8.0 is the proof.
- Human follow-up: add `save-status`, `save-warning`, `plan-approximate`, `edit-status` to the protected design-standard data-testid list.
- Spec question: stale-delete message wording (`({error})` in criterion 5 vs ` — {error}` in plan/code); plan wording stands.
- `factory/decisions.md` has uncommitted changes (planner and QA appended).

- Session 2 (BUILD-2): task came back to Build with no CI failure text or log path in the prompt; `gh` is denied here. Local `factory/validate all` passes. Parked rather than dispatching Build blind. Suspect the contract tests (DELETE /api/households/mealplans/{id}) against Mealie v2.8.0. Resume with the CI log as Build's fix list.

- Session 3 (REV2): Build fixed CI failure (integer mealplan ids) in ad988a4; validate all passed (595 passed, 37 skipped). Correctness pass: 6 findings (3 important, 3 nit), all resolved non-blocking by QA (list-retry/additive list are outside plan criteria). QA: Pass With Minor Issues. Contract tests still unverified locally; CI against Mealie v2.8.0 is the proof.
- QA accidentally overwrote factory/decisions.md, then restored it; diff shows only 6 added lines.

## Follow-ups
- Also fold in: nothing-new path should report a list gap; optionally block swap/regenerate during a save.
- "Save list tracking hardening": track which recipes are on the Mealie list so failed list-adds retry on re-save (also fixes double-add on swap-back); fail a slot when Mealie's create reply has no id; persist stale-delete failure on the slot; remove dead `SAVE_STALE_LEFT` alias in `web/messages.py`. Consider list reconciliation when slots are swapped.
