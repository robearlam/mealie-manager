# T028 notes

- Build 2740d97; `factory/validate all` re-run by orchestrator: pass (1094 passed, 21 skipped).
- Build did not visually check 1120px/375px, light/dark. Not verified.
- Build gaps: no bottom padding for sticky Save bar on phones; table roles under display:grid not checked with a screen reader.
- Correctness pass (medium): 5 findings, all passed to QA as carry-forwards (1 important: summary counts all suggestions not pending; 4 nits: weak overflow test, DOM/visual order of actions, CSS alt-text content, leftover label capitalisation). QA decision: all 5 confirmed as non-blocking; verdict Pass With Minor Issues.

## Follow-ups
- Playwright screenshots at 1120px/375px, light/dark, compared to mockups (visual criteria unverified).
- Bottom padding for sticky Save bar on phones.
- Force the long name into the overflow test (single recipe or assert presence).
- Callout should count only pending suggestions (T030).
- Check table roles under display:grid with a screen reader.
