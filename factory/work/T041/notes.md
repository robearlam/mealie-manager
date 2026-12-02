# T041 notes

- Build e70517c; validate all passed (1503 passed, 21 skipped).
- Correctness pass: 3 findings (all nit). QA: #1 confirmed non-blocking (422 re-render selects recommended model, "Key accepted" wording); #2 confirmed non-blocking (unlinked provider GET is a no-op, per plan); #3 rejected.
- Not verified: editing form layout at desktop/phone width (no CSS change). T044 browser flow should cover.

## Follow-ups
- On the unlisted-model 422, preselect the stored model and use model-appropriate status wording instead of "Key accepted".
- Give feedback when opening the picker for an unlinked provider (stale tab).
- Check editing form layout at desktop/phone width (T044).
