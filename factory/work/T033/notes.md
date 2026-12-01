# T033 notes

- Plan: AT-022 enabled here; AT-028 stays pending for T038 (integration tests mirror it).
- Build: commit 7b045fa, validate all green (1222 passed, 99 skipped). Verified commit exists; remaining uncommitted files are work files only.
- Build bridge: `provider-picker` testid added to providers panel for AT-022; T034 should replace it with the real add form.
- Correctness pass (medium): 6 findings (2 important, 3 nit, 1 pre_existing), all passed to QA as carry-forwards for confirm/reject:
  1. classification.py:664 inline serial batches on plan create (latency).
  2. classification.py:668 labels omitted/invalid by the model never stored and re-requested every plan; no `failed` set.
  3. base.py:189 prompt collapses keys but parsers match original keys (whitespace keys never match).
  4. classification.py:659 unreadable key / missing factory reported as classification failure.
  5. repositories.py:461 not_in with many params (pre-existing pattern).
  6. pages.py:228 classify_text relies on request.state.ai_provider_name; routes lacking set_ai_enabled drop the notice.
- QA outcome: Pass With Minor Issues, no blocking. Findings 1 and 4 rejected as defects (accepted in plan); 2, 3, 6 confirmed non-blocking; 5 pre-existing.
- Carry-forward for T034: replace the `provider-picker` bridge with the real add form.

## Follow-ups
- Harden classification on the plan path: (a) collapse keys consistently between prompt and parser; (b) stop re-requesting omitted/invalid labels every plan or surface them; (c) chunked/background classification for very large first runs; (d) chunk `not_in` deletes; (e) remove `provider-picker` bridge when T034 lands.
