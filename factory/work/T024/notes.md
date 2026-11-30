# T024 notes

- Plan -> Build -> QA, no send-backs. Build commit e920a72; validate all passed (594 passed, 37 skipped).
- Correctness pass (/code-review medium): 7 findings (3 important, 4 nit). QA confirmed 1, 3, 4, 5, 6 as non-blocking; treated 2 as a spec question (plan accepts an additive list); rejected 7.
- Unverified: contract test for DELETE /api/households/mealplans/{id} skipped locally (no MEALIE_TEST_URL); CI against Mealie v2.8.0 is the proof.
- Human follow-up: add `save-status`, `save-warning`, `plan-approximate`, `edit-status` to the protected design-standard data-testid list.
- Spec question: stale-delete message wording (`({error})` in criterion 5 vs ` — {error}` in plan/code); plan wording stands.
- `factory/decisions.md` has uncommitted changes (planner and QA appended).

## Follow-ups
- "Save list tracking hardening": track which recipes are on the Mealie list so failed list-adds retry on re-save (also fixes double-add on swap-back); fail a slot when Mealie's create reply has no id; persist stale-delete failure on the slot; remove dead `SAVE_STALE_LEFT` alias in `web/messages.py`. Consider list reconciliation when slots are swapped.
