# T019 — Allow-listed auto-import
Epic: E6
Milestone: M2
Depends on: T018
Size: S
Priority: 40
Acceptance tests: AT-012

## Summary

A suggestion from an allow-listed site is imported at once, without review, and applied like an
approval (PRD feature 8, ADR-007 step 8).

## Scope

In scope:
- In the pipeline, a URL whose host matches an allow entry gets `create_from_url` immediately,
  status `auto_imported`, and is applied to its target exactly as `approve` does (share the code
  with T018). Unlisted domains still go to the queue; deny wins before any fetch (already T017).
- An import failure for an allow-listed URL drops it with a logged reason and does not fail the
  plan. The queue shows `auto_imported` entries with a visible label so the user can see what was
  added.
- Enable AT-012 (`test_f08_site_lists.py`) by deleting its skip markers, nothing else.
- Integration tests: allow plus subdomain, allow plus variety refusal (imported but not applied),
  import failure, deny and allow for the same domain cannot coexist (one row).

Out of scope: rolling back imports when the plan is never saved (ADR-007: not rolled back).

## Acceptance Criteria

- [ ] An allow-listed suggestion appears in `fake_mealie.recipes` before the plan is saved, with
      no `pending` element for it.
- [ ] All five AT-012 tests pass with unchanged assertions.
- [ ] The import code path is shared with approve, covered by one set of unit tests.
- [ ] `factory/validate all` passes.

## Notes

The import-before-save behaviour is documented in ADR-007 (consequences). Mention it in the README
settings section so it is not a surprise.
