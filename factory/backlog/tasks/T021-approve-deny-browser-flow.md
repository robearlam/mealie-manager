# T021 — Approve and deny browser flow
Epic: E7
Milestone: M2
Depends on: T019
Size: S
Priority: 20
Acceptance tests: None

## Summary

The browser test M2's exit criteria ask for: link a provider, generate a plan, approve one
suggestion and deny another (testing standard, browser level).

## Scope

In scope:
- `tests/browser/test_suggestions.py`, `@pytest.mark.browser`, using the `live_server` fixture. It
  completes setup, saves the Mealie connection against the fake, links a provider through Settings
  with `FakeUrlFinder` behind the `finder_factory` seam (T013), generates a plan with two pending
  suggestions, approves one and denies the other, and checks the approved recipe in the slot and
  the denied one gone from the queue.
- The test waits on elements (`expect(...)`), not `networkidle`.
- Any small template fix the browser exposes (for example HTMX targets for the approve and deny
  buttons), with an integration test for the fix.

Out of scope: new browser flows beyond this one.

## Acceptance Criteria

- [ ] The test passes headless under `factory/validate test`, finishing in under 30 s.
- [ ] No `time.sleep` and no `networkidle` in the new test.
- [ ] Browser assertions use `data-testid` only.
- [ ] `factory/validate all` passes.

## Notes

HTMX swaps after approve and deny may replace the queue partial only; the slot grid then has to
refresh too, for example with an `HX-Trigger` event or by returning both fragments. Decide in Plan
and note it.
