# T013 notes

- Plan: planner had no shell; advance accepted the plan, so artifact path was correct.
- Build: commit d4c040e, validate all passed (923 passed, 41 skipped). No acceptance markers removed (per plan).
- Correctness pass (medium): 5 findings, all rated nit, passed to QA as carry-forwards:
  1. providers.py:296 Test with blank model uses default, not stored model
  2. providers.py:303 delete always reports "Removed" even when not linked
  3. provider_section.html: duplicate data-testid error-api_key across blocks; buttons lack testids
  4. settings.py:699 `/providers/active` route ordering fragile
  5. providers.py:320 active_finder vs active_name differ; unreadable key silent
- QA decision: Pass With Minor Issues. #1, #3, #5 rejected; #2 real but follows plan's quiet-200 decision (non-blocking); #4 non-blocking (order pinned indirectly by tests).
- QA couldn't append its two spec-question resolutions to factory/decisions.md (no edit tool); proposed entries are under Follow-ups in qa.md.

## Follow-ups
- Small cleanup: `ProviderService.delete` returns bool (route shows PROVIDER_NOT_LINKED when False), `active_finder` reuses `active_name()`, add comment/test pinning `/providers/active` route order.
- Anthropic default model constant is past end-of-life (claude-sonnet-4-5); T017 or T020 live run must replace it.
