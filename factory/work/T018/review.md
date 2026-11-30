# T018 QA Review: Approve and deny suggestions

Run: RUN-2026-11-30-T018-QA-REV2. Base: f93e6cf. HEAD: d0de9b1.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint PASS, typecheck PASS, test PASS (1018 passed, 23 skipped, 3 deselected). No blocking issues. Four non-blocking issues are recorded below.

## Acceptance Criteria Review

- Approve calls `create_from_url` once and stores `approved` plus `mealie_recipe_id`: met. `SuggestionService.approve` does this. Tested in `test_approve_fills_the_empty_slot_and_caches_the_recipe`, and AT-011.
- Placement applied when still valid (fill needs empty, swap needs cooked): met. `_apply` uses `placement_fits`, then `PlanEditService.swap`.
- Imported but not applicable (slot changed, variety refusal, no target, placement none, follow-up read fails): met. `_apply` returns the matching message, the row stays approved and the slot is untouched. Tests exist for each case.
- Mealie failure in `create_from_url` or `get_recipe` leaves the row pending with `exc.user_message` shown: met. The `except MealieError` returns before any commit. Tests cover 400, local-blocked, auth and a failing `get_recipe`.
- Second approve is a no-op with "Already imported"; unknown id gives 404: met (`test_approving_twice_makes_no_second_request`, route tests).
- Deny stores the normalised URL, sets `denied`, makes no Mealie call and leaves slots alone: met. Non-pending deny shows a status.
- A denied URL is never stored as pending again until cleared: met. `_process` checks `self._denied.is_denied(url)` (line 297). Tested after deny and after clear.
- Find re-runs discovery, skips known URLs, and does not re-target a slot that has a pending suggestion: met. `_start` pre-fills `claimed` from pending rows. `DISCOVERY_NOTHING_NEW` is shown when nothing is stored.
- Denied URLs settings section with count, clear route and status: met (`denied_urls.html`, `clear_denied_urls`, `test_denied_urls_routes.py`).
- No Mealie write while pending, and no LLM text stored: met (`test_reply_text_is_never_stored_or_sent_to_mealie`, AT-011 test one).
- Unauthenticated redirects: met. The routes sit in guarded routers, and route tests cover each.
- AT-011 four tests and two F09 tests pass with markers deleted: met. The diff to the acceptance files is marker deletions only (6 and 2 lines).
- `factory/validate all` passes: met, reproduced.

AT-013 is flagged `enabled = true` while one F09 test keeps its skip marker. This is the orchestrator's decision, so it is not a defect. It differs from plan D1, which said `enabled = false`. I recorded that in `factory/decisions.md`. T019 must delete the remaining marker.

No workflow files changed. No schema change. No earlier acceptance assertions were weakened: the acceptance diffs only remove skip markers.

## Correctness Pass Findings

1. `pages.py:296`, deny returns 409 when Mealie is not connected. Spec question, non-blocking. Plan D6 says 409 on approve and deny, and the plan notes it can't occur once suggestions exist, because a Mealie connection can only be replaced after a successful test. Resolution appended to `factory/decisions.md`. Deny could skip the Mealie dependency, but that would deviate from D6.
2. `suggestion.py:155`, double submit calls `create_from_url` twice. Spec question, non-blocking. The plan's Risks accept it: Mealie's 409 is shown on the second request, and the forms use `hx-disabled-elt`. The row is only written `approved` once.
3. `suggestion.py:156`, `create_from_url` and `get_recipe` share one try block. Spec question, non-blocking. This is accepted in Risks, and the acceptance criterion explicitly requires `pending` when `get_recipe` fails. The recipe appears in the library on the next refresh.
4. `suggestion.py:160`, non-`MealieError` after the commit leaves the row approved but unplaced. Confirmed as a non-blocking Low issue (see Issues). It is a generic unexpected-exception path, and the recipe is still imported and cached, so it is available in swap options.
5. `suggestion.py:200`, deny marks only one row. Confirmed as a non-blocking Low issue. The criterion holds: the URL is never stored as pending again, and a plan holds at most one row per URL. Another plan's already-pending row with the same URL stays approvable. Approve doesn't check the denied list.
6. `settings.py:54`, the router-wide COUNT dependency. Confirmed as a non-blocking Low nit. The plan chose this pattern, and a COUNT on a small table is cheap. It is not a defect.

## Issues

No blocking issues.

Non-blocking:

1. Low. Approve commits `approved` before `_apply`, and `_apply` catches only `MealieError`. An unexpected exception gives a 500 while the row is approved and unplaced. Doesn't block: outside normal use, and the recipe is imported and in the cache.
2. Low. Deny and approve don't cross-check same-URL pending rows on other plans, and approve ignores the denied list. Doesn't block: no acceptance criterion requires it, and it needs a deny on one plan while another plan has the same URL pending.
3. Low. `set_denied_count` runs a COUNT on every settings route. Doesn't block: cheap, and an accepted plan design.
4. Medium. Deny (a local-DB-only action) 409s without a Mealie connection (D6). Doesn't block: unreachable in practice, and it follows a recorded decision.

### Follow-ups

Candidate follow-up task: harden suggestion review. Catch unexpected exceptions in `_apply`, so an approved row always gets a message. On approve, refuse or flag a URL that is now in `denied_urls`. When denying, also mark other pending rows with the same normalised URL as denied. Optionally drop the Mealie dependency from deny. Separately, T019 must remove the remaining F09 skip marker.

## Test Coverage Review

- Unit: `placement_fits` covers every placement and slot-kind combination, including `none` and a missing slot.
- Service integration (about 25 new tests): approve fill and swap, a slot changed by the user, a variety refusal, a NULL target, placement none, a repeat approve with no second request, import failures (400, local-blocked, auth), a failing `get_recipe`, a failing history read, deny, deny after approve, a denied URL never coming back until cleared, the re-run skipping stored URLs and pending targets, and no LLM text stored.
- Route integration: `test_suggestion_routes.py` and `test_denied_urls_routes.py` cover success, 404, the unauthenticated redirect, the HTMX partial, and the Mealie-not-connected 409. The updated plan-discovery test asserts that approve and deny forms exist only on pending rows.
- Acceptance: AT-011 (four tests) and two F09 tests are enabled and pass. The third F09 test stays skipped (T019).
- Each criterion has a test that would fail without the change.
- Not run: contract tests (no `MEALIE_TEST_URL`). No new `MealieClient` method was added, so no criterion depends on them. Browser flow is T021.
