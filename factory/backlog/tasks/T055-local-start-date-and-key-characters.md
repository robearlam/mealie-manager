# T055 — Local start date and key characters
Epic: E19
Milestone: M7
Depends on: None
Size: M
Priority: 80
Acceptance tests: AT-046, AT-047

## Summary

The default start date is tomorrow by the server's local date, and a key with a non-ASCII character
gets a message instead of an HTTP 500 (PRD 006 C6 and C7, ADR-019).

## Scope

In scope:
- `SystemClock.today()` is the local date derived from `now()`; `now()` and stored times stay UTC.
  Update `tests/unit/test_clock.py`, which assumes the local date is never before the UTC date.
- The Dockerfile installs `tzdata`; `docker-compose.yml` sets `TZ: ${TZ:-UTC}` with a comment.
- `MealieSettingsService` and `ProviderService` refuse a non-ASCII key, typed or stored, before
  building any client, with "The API key contains characters a key can't have. Paste the key
  again." Nothing is saved, the key is never echoed, other typed values are kept.

Out of scope: checking the URL, changing `FixedClock`, a `TZ` setting in the app.

## Acceptance Criteria

- [ ] AT-046 and AT-047 are enabled and pass.
- [ ] Integration tests cover Mealie Save and Test with a stored key, and Save on Change model.
- [ ] A packaging test checks `tzdata` in the Dockerfile and `TZ` in `docker-compose.yml`.
- [ ] `factory/validate all` passes.

## Notes
