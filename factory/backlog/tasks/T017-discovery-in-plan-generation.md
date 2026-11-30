# T017 — Web discovery in plan generation
Epic: E6
Milestone: M2
Depends on: T013, T014, T015, T016
Size: L
Priority: 60
Acceptance tests: AT-009, AT-010

## Summary

When a provider is active, plan generation also asks it for recipe URLs, Mealie validates them, and
the survivors appear in the plan page's review queue, writing nothing to Mealie (PRD features 2
and 6, ADR-007 pipeline steps 1 to 7 and "No provider").

## Scope

In scope:
- `services/suggestion.py`: the pipeline. Runs after library planning when `active_finder()` is not
  `None` and (`suggestion_count > 0` or the plan has empty slots). Asks for
  `suggestion_count + empty_slots` URLs using the plan's non-staple ingredient keys and the deny
  list as `exclude_domains`. Per URL, in order, dropping at the first failure: normalise; deny
  domain (before any fetch); in `denied_urls` or already on this plan; equals a cached recipe's
  `org_url` (treated as that library recipe, never a suggestion); `test_scrape` fails; shares no
  non-staple key with the plan and fills no empty slot; then `place`. Survivors are stored as
  `pending` with their placement. Allow-listed domains are treated as unlisted here (T019).
- An `LlmUnavailableError` or `LlmAuthError` during discovery leaves the library plan intact and
  shows a status message naming the provider (use "<Provider> rejected the API key" for auth);
  the plan page still renders. Nothing else from the reply is kept.
- `POST /plans` runs the pipeline after the plan is generated; the plan page lists suggestions as
  `suggestion-<id>` with `data-status`, `data-placement`, `suggestion-title`, `suggestion-site`
  and `suggestion-ingredients`. Approve and deny buttons are not rendered yet (T018).
- With no active provider the plan page shows `ai-disabled-notice`: "Link an AI provider to find
  recipes on the web". With `suggestion_count=0` and no empty slots the finder is not called.
- Enable AT-009 (`test_f02_llm_providers.py`) and AT-010 (`test_f06_web_suggestions.py`) by
  deleting their skip markers, nothing else. Integration tests for the pipeline's drop reasons and
  for provider outage.

Out of scope: approve, deny and denied URLs (T018), allow-list import (T019), re-running discovery
via `POST /plans/{plan_id}/suggestions/find` (T018).

## Acceptance Criteria

- [ ] All six pending F02 tests and all six pending F06 tests now pass, with unchanged
      assertions.
- [ ] A deny-listed domain triggers no `test_scrape` request (checked on `fake_mealie.requests`).
- [ ] `fake_mealie.writes` stays empty for any plan with suggestions.
- [ ] Planning with no provider, or with a provider that fails, still returns the library plan.
- [ ] The finder is called at most once per plan generation, with `suggestion_count + empty_slots`.
- [ ] `services/` imports nothing from `web/`; `factory/validate all` passes.

## Notes

This is the riskiest task of M2; if it overruns, move the outage-message handling to a small
follow-on task rather than weakening the pipeline tests. The suggestion's `target_slot_id` for
`none` placement is null and the queue shows it as an extra option (ADR-007).
