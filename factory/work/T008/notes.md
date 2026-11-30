# T008 notes

- Plan: decisions appended to factory/decisions.md by planner. Design-standard testids (swap-…, clear-…, slot-options, option-…, regenerate, edit-status) need a human edit to the protected standard.
- Build: commit c0f6568, validate all passed (541 passed, 36 skipped). No acceptance markers to remove (none mapped to T008).
- Correctness pass: 4 findings, all passed to QA as carry-forwards:
  1. pages.py:745 swap rejection returns 422; htmx 2 doesn't swap 4xx (important per reviewer)
  2. pages.py:776 invalid seed silently randomised (nit)
  3. planning.py:543 regenerate leaves plan status unchanged (nit; planner decided this deliberately)
  4. plan_editing.py:373 history_for Mealie call on each options/swap; error handling inconsistent with clear (nit)
  QA decision: all 4 rejected (422 is swapped via htmx responseHandling in base.html; seed rule is specified; status unchanged is a plan decision; history read behaviour per criterion 8). Verdict: Pass With Minor Issues, no blocking.
- QA wrote the review to both review.md and qa.md (duplicate; identical).

## Follow-ups
- Add the six T008 testids (swap-…, clear-…, slot-options, option-…, regenerate, edit-status) to factory/standards/design-standard.md (protected; needs a human).
- Product decision: re-saving an edited saved plan duplicates Mealie entries (inherited from T009).
