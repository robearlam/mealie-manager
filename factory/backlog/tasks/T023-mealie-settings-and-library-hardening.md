# T023 — Mealie settings and library hardening
Epic: E2
Milestone: M2
Depends on: T010
Size: M
Priority: 95
Acceptance tests: None

## Summary

Fix the non-blocking defects T003, T004 and T008 left behind in the Mealie settings, the library
refresh and the shared messages, before M2 adds more callers of the same code.

## Scope

In scope:
- Build `MealieClient` inside the `try` in the settings check and map `httpx.InvalidURL`,
  decoding errors and other `httpx.RequestError`s to the unreachable message (today
  `http://[abc` gives a 500). Unit test for a bad-port and a bad-IPv6 URL.
- A clearer message when Mealie answers with a redirect (3xx), without following it.
- `_check` returns the resolved key so `save()` resolves it once; one definition per Mealie error
  message.
- Library refresh skips and logs a malformed list entry or a failed detail fetch instead of
  failing the whole refresh, keeping the cached copy. Tests for both.
- Move the shared message constants to a layer-neutral module so `services/` no longer imports
  `web/` (two known imports), and add an import-direction test (`services` and `domain` never
  import `web`).
- Share the integer parsing between `PlanForm` and `_in_range`, ASCII digits only, no sign;
  move `NO_RECIPE_SLOT` above the F12 comment in `messages.py`; make `PlanService`'s `client`
  argument required.

Out of scope: new Mealie endpoints (T015) and any user-visible wording change except the redirect
message.

## Acceptance Criteria

- [ ] `http://[abc` as the Mealie URL returns the existing unreachable message with status 200
      and nothing is saved.
- [ ] A refresh with one malformed recipe out of three caches two and reports the failure.
- [ ] An automated test fails if any module under `services/` or `domain/` imports `web`.
- [ ] `+5` and `٣` (non-ASCII digit) are rejected by the plan form's integer fields.
- [ ] All existing acceptance tests still pass unchanged; `factory/validate all` passes.

## Notes

This bundles follow-ups from T003, T004 and T008 (E2 and E4 reviews). The import-direction test
protects T013 and T017, which add services; land this before them if possible.
