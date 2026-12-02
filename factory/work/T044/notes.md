# T044 notes

- Build `ddf58b3`; QA: Pass With Minor Issues, no blocking issues.
- Correctness pass: 5 findings. QA confirmed 1, 2, 3, 5; accepted 4 from the CSS without seeing it.
  Details and severities in `qa.md`. Finding 1: the new spill check could fail falsely in CI
  (`tests/browser/test_settings_cards.py:122`; skip elements with no client rects).

## Not verified
- Criterion 10 ("9 skipped"): the keyless smoke command was denied; no smoke test was run.
  Not worked around, to avoid billed calls. A human should run the command in `plan.md`.
- Criterion 11 mockup match: no visual comparison in QA.

## Follow-ups
- "Settings form polish and test hardening" (see `qa.md`): spill check, field/button gap,
  Change model button alignment, classification smoke test accepting empty labels.
