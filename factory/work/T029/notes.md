# T029 notes

- Plan, Build (54942c8), QA all done. QA verdict: Pass With Minor Issues, no blocking issues.
- Correctness pass: 6 findings (1 important, 5 nits) passed to QA as carry-forwards; QA resolutions are in qa.md.
- Unverified: visual pass (375px, 44px tap targets, dark mode, focus after hx-get swap). Build did not do it and QA could not fully do it. T031 (restyle browser checks) should cover it.
- The QA agent could not append to factory/decisions.md. Its resolutions are only in qa.md.

## Follow-ups
- "How plans are made" panel hard-codes 14 days. Render the saved no_repeat_days instead.
- Provider header form margin specificity clash in app.css.
- Status state: mark error states for planning/sites/denied-urls/providers. DENIED_URLS_NONE should not render as success.
- Replace hard-coded px sizes in app.css with tokens.
- Add a per-provider data-status test.
