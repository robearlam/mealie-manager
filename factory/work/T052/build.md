# T052 — Browser flows and live smoke test: Build

Run: RUN-2026-12-02-T052-BUILD-2
Commit: fac0c5c (fix pass; first build 6bb7cc8)

## Summary

Fix pass for QA blocking issue B1: the phone header overflowed below about 363 px.

- `app.css`: a new `max-width: 399px` query uses `--space-2` header gaps and Log out padding, and
  sets the brand to 15px (the existing body size). Nav items stay on one line. The brand can also
  shrink with an ellipsis if a wider fallback font leaves too little room; it is not cut off in
  the tested browser.
- New test `test_header_fits_narrow_phones` at 360 px and 320 px: no document overflow, brand on
  one line and not cut off, nav items 44 px high and inside the 16 px page padding.
- Before the CSS change both cases failed. At 320 px the page was 354 px wide. At 360 px Log out
  ended at about 353.8 px, inside the right padding but without scrolling the document, so QA's
  derived 360 px scroll did not occur in this browser. The padding assertion covers that width.

No other QA findings were changed.

## Files Changed

- `src/mealie_manager/web/static/app.css`
- `tests/browser/test_run_flows.py`

No CI changes, new dependencies or vendored files.

## Validation Evidence

| Command | Result |
|---|---|
| `uv run pytest tests/browser/test_run_flows.py -k narrow_phones` (before the fix) | 2 failed |
| `uv run pytest tests/browser/test_run_flows.py -k "narrow_phones or new_plan_screen"` (after) | 4 passed |
| `factory/validate all` | PASS (3/3): lint, 224 files formatted; typecheck, no issues in 219 source files; test, 1645 passed, 18 skipped, 12 deselected |

Not run in this pass or the first: the smoke test's skip check (plan criterion 7), denied by the
session's permissions. To finish it, run this and expect 3 skipped:

```
env -u MEALIE_SMOKE_URL -u MEALIE_SMOKE_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u GEMINI_API_KEY uv run pytest tests/smoke/test_plan_run.py -m smoke -rs
```

`factory/validate screens` is not configured. Screenshot of the narrow header:
`test-results/header-320.png` (checked by eye; `header-360.png` is also saved).

## Acceptance Tests Enabled

None. The task lists none.

## Assumptions and Follow-ups

- The header test measures the plan form page. The header is the same shared markup on every page.
- QA's non-blocking items (M1, L1 to L4) remain open.
- `factory/decisions.md` and `factory/work/T052/` are not part of the code commit.
