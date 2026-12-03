# T055 QA — Local start date and key characters

Task: T055
Run: RUN-2026-12-03-T055-QA
Date: 2026-12-03
Base: 9b324daf950d44e7d789a5294a39539b2011b786
Head: ccc97d0

## Verdict

**Pass With Minor Issues**

All 7 plan criteria and all 4 task criteria are met. QA ran `factory/validate all` and it passed
3/3: lint, typecheck, and 1708 passed, 34 skipped, 12 deselected. That matches the build record.
There are no blocking issues.

Of the three correctness-pass findings:
- Finding 1 is a spec question. The behaviour it describes is what plan criterion 6 and the
  plan's recorded decision ask for.
- Finding 2 is also a spec question, covered by the plan's fourth recorded decision.
- Finding 3 is a confirmed Low documentation gap, outside the task's scope.

One check could not be run: `docker build`. Criterion 3 is met by the file contents, but the new
`apt-get` layer is first built in CI's docker job.

The task names no mockup and changes no template, route, style or `data-testid`, so the `screens`
check does not apply. There is no `.github/` change and no new dependency.

## Acceptance Criteria Review

| # (plan) | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | `TZ=Australia/Sydney` at 2026-12-03 21:00 UTC → `start` defaults to `2026-12-05`; `TZ=UTC` → `2026-12-04` | Met | `clock.py:22` `self.now().astimezone().date()`. `pages.py` adds one day to `today()` and is unchanged. AT-046 (`test_f45_default_start_follows_the_local_date`, both zones) passes in QA's run. The diff of the file removes only the `@pytest.mark.skip` line. |
| 2 | `SystemClock.now()` stays aware UTC; `today()` is the local date of `self.now()`; `FixedClock` unchanged | Met | `now()` is unchanged (`datetime.now(UTC)`). `today()` derives from `self.now()`, so a subclass that overrides `now()` gets the right date (the acceptance test relies on this). `FixedClock` has no diff. The docstring was updated. `test_system_clock_today_is_the_local_date` covers Sydney (+1 day), UTC (same day) and Los Angeles (−1 day), and asserts `now()` is unchanged and has offset 0. |
| 3 | Dockerfile installs `tzdata`; compose sets `TZ: ${TZ:-UTC}` under `mealie-manager` with a comment above | Met (file contents); build not run | Dockerfile: the `RUN apt-get update && apt-get install -y --no-install-recommends tzdata && rm -rf /var/lib/apt/lists/*` line runs as root, before `WORKDIR` and `USER app`. `FROM python:3.12-slim` is unchanged. Compose: the comment and `TZ: ${TZ:-UTC}` sit under `mealie-manager.environment`. `test_image_has_zone_files_and_compose_passes_tz` checks both. `docker build` was not run by Build or QA (see "Checks QA could not run"). |
| 4 | Mealie Save and Test with a non-ASCII key, typed or stored, answer below 500 with the exact message in `mealie-status`; no client is built, no request is sent, nothing is written; a non-HTMX Save keeps the URL; the key is not echoed | Met | `settings.py:146-151`: `_resolve_key` checks `isascii()` on either source, and `_check` returns before `MealieClient(...)` (`:169`). `save` returns the failed result without writing. AT-047 `test_f46_mealie_key_is_refused_before_any_request` covers a typed key on both routes: status, message, no echo, `fake_mealie.requests == []`, the URL kept on Save, and no card. The integration tests cover a stored key with a blank field on Save, on Test with a URL, and on the card's empty-body HTMX Test (`data-status="error"`, no request, ciphertext unchanged). They also cover a typed key over a good saved connection (ciphertext unchanged, no echo, and HTMX Test returns only the status wrapper). |
| 5 | Check key, provider Save, Change model GET and POST with a non-ASCII key (typed or stored) show the message; no adapter is built, no dropdown, Save stays disabled, the stored row is unchanged, the typed key is not echoed | Met | `providers.py:161-167`: `_resolve_key` raises `KeyCharactersError` (an `LlmError`) before `check_key` calls `_finder_factory` (`:185`). `link`, `change_model` and `choices_for_stored` all go through `check_key`, and their existing `except LlmError` paths show `user_message`. AT-047 covers provider Check key and Save for all three providers (no dropdown, Save disabled, no card, `key_checks == []`) and Change model GET with a stored key. `test_save_model_with_a_stored_non_ascii_key_shows_the_message` covers Change model POST: 200, message in `provider-anthropic-status`, no select, no echo, `chosen_model` still `m-old`, no new key check. The service tests cover `link` with a typed key (nothing written) and a blank key over a stored bad key (row unchanged). |
| 6 | A stored non-ASCII key never causes a 500 elsewhere: `connection()` returns None; `finder()` and `classifier()` return None without a factory call | Met | `settings.py:124-125` and `providers.py:262-263`. A grep of `src/` shows that `MealieClient` is built only in `settings._check`, `web/deps.get_mealie_client` and `plan_run._perform`. The last two read from `connection()`. Adapters are built only through `ProviderService`, so there is no way around the check. `test_stored_non_ascii_key_counts_as_not_connected` (`connection()` is None, `POST /plans` below 500, no request). `test_a_stored_non_ascii_key_gives_no_finder_or_classifier` uses factories that raise if called. |
| 7 | `factory/validate all` passes | Met | QA run: PASS 3/3 (lint; mypy, 231 files; pytest 1708 passed, 34 skipped, 12 deselected). |

Task criteria:
- AT-046 and AT-047 are enabled and pass, and `acceptance.toml` sets `enabled = true` for both.
  Met (rows 1, 4, 5).
- Integration tests cover Mealie Save and Test with a stored key, and Save on Change model. Met
  (rows 4, 5).
- A packaging test checks `tzdata` and `TZ`. Met (row 3).
- `factory/validate all` passes. Met.

Checks QA could not run:
- `docker build`. It is not part of `factory/validate`, and QA may run no other command.
  Criterion 3 depends on it only in that the image must still build. The line is the standard
  Debian form on a Debian-based slim image and runs as root, so the risk is low. CI's docker job
  is the first real build.
- Contract tests skip without `MEALIE_TEST_URL`. No `MealieClient` method changed, so no criterion
  depends on them.

Plan and design conformance:
- The code follows the plan's approach step by step: the `_resolve_key` / `_stored_key` split in
  both services, `KeyCharactersError` built like `StoredKeyUnreadableError`, `str.isascii()` only,
  and no `UnicodeEncodeError` catch (ADR-019).
- The message is the PRD's exact text, as a constant in `messages.py`.
- No change in `web/`. Imports still point downward. No schema change.
- The behaviour of earlier paths is preserved. A blank typed key still falls back to the stored
  key. Provider keys are still stripped and Mealie keys are not, as before.
- The only changes to earlier tests are the two acceptance files (skip markers only) and
  `test_system_clock_is_aware_utc`. That test's assertion was widened from {UTC date, +1} to
  {−1, UTC date, +1}. The task scope asks for this, because the old assumption is false under
  ADR-019. It is not an acceptance test.

## Correctness Pass Findings

1. **`services/providers.py:262`: a stored non-ASCII provider key with a chosen model turns AI off
   silently, while `active_name()` still reports it on.** Spec question, non-blocking (Medium). The
   scenario holds:
   - `set_ai_enabled` and `_perform` use `active_name()`, so the plan page shows AI as on and the
     run does not skip the AI steps up front.
   - `SuggestionService.discover` then gets `finder() is None` and marks Search and Check
     "skipped", with no note.
   - `ClassificationService` logs `NoClassifier` and reports the generic classification failure.
   - Nothing tells the user to paste the key again until they press Check key or Change model.

   This is exactly what plan criterion 6 and the plan's recorded decision ask for: "same treatment
   as an unreadable key". It is also how a stored key that can't be decrypted already behaves on
   the run path. Before this task, the same stored key made the run fail with an unhandled header
   encoding error, so this is an improvement, not a regression. The settings card for a non-ASCII
   key still shows "Key saved", unlike the unreadable case (see finding 2). The PRD's C7 examples
   are about Test, Check key and Change model, and those all show the message. Surfacing it on the
   run would need a new decision. Candidate follow-up.
2. **`services/settings.py:124`: `view()` does not flag a stored non-ASCII Mealie key, so Settings
   shows "Connection saved" while the plan pages say Mealie is not connected.** Spec question,
   non-blocking (Low). The scenario holds. The plan records this choice ("The settings page's
   initial status for a stored non-ASCII key is unchanged — the PRD asks for the message when the
   key is checked or used from Settings, not on page load"). Pressing Test connection on the card
   shows the message (covered by the HTMX empty-body test). Such a key can only exist from before
   the upgrade.
3. **`docker-compose.yml:19`: `TZ` is not documented in the README's environment table, the
   `docker run` examples or `.env.example`.** Confirmed, non-blocking (Low). QA checked all three at
   HEAD, and none mentions `TZ`. A `docker run` user gets UTC and has no hint to pass `-e TZ=...`.
   The task's scope and ADR-019 name only the Dockerfile and `docker-compose.yml`, and PRD 006's
   Environment section asks only for "the `docker-compose.yml` example sets `TZ` with a comment".
   So this is a documentation gap outside the delivered scope, not a broken criterion.

Carry-forward notes:
- "The planner had no shell; Build reports the plan's code claims held." QA confirmed this
  independently. The plan's claims about `_check`, `except LlmError` in the routes, the only
  `today()` caller, and where clients are built all match the code.
- "Build did not run `docker build`": recorded above as a check not run.

## Issues

| # | Severity | Blocking | Issue | Why it doesn't block |
|---|---|---|---|---|
| 1 | Medium | No | Spec question: a stored non-ASCII provider key with a model makes Make plan and Find more skip web search with no note. Classification reports only a generic failure, and AI still shows as on (finding 1). | Follows plan criterion 6 and its recorded decision. Same as the existing unreadable-key path. Better than before (a failed run). Needs a pre-upgrade bad key. |
| 2 | Low | No | Spec question: the Mealie settings card shows "Connection saved" for a stored non-ASCII key until Test connection is pressed (finding 2). | Recorded plan decision. Test connection shows the message. Only reachable with a key stored before the upgrade. |
| 3 | Low | No | `TZ` is not documented in the README env table, the `docker run` examples or `.env.example` (finding 3). | Outside the task's and ADR-019's scope. Compose, the documented main path, sets it with a comment. |
| 4 | Low | No | `docker build` was not run, so the new `apt-get` layer is unproven until CI's docker job. | A check not run, not a defect. The line is the standard Debian form, runs as root, and has a packaging test. |
| 5 | Low | No | QA's spec-question resolutions (findings 1 and 2) are not yet in `factory/decisions.md`. QA has no edit or append tool here, and rewriting the 815-line shared file risked corrupting it. | Record-keeping gap, not a code defect. The exact lines are below for the orchestrator to append. |

Lines for `factory/decisions.md` (append under `## T055 plan (RUN-2026-12-03-T055-PLAN)`):

```
- T055 (RUN-2026-12-03-T055-QA): A stored non-ASCII provider key with a chosen model makes Make plan and Find more skip web search with no note and classification report only its generic failure, while AI still shows as on — spec question, non-blocking; it is the "same treatment as an unreadable key" the plan decided (criterion 6), the run failed outright before T055, and telling the user on the plan page to paste the key again would need a new decision.
- T055 (RUN-2026-12-03-T055-QA): The Mealie and provider settings cards keep their normal initial status ("Connection saved", "Key saved") for a stored non-ASCII key until Test connection, Check key or Change model is pressed — spec question, non-blocking; it follows the plan's recorded decision, and PRD 006 C7 asks for the message on those actions only.
```

### Follow-ups

Candidate follow-up task, "Surface stored bad keys and document TZ":
- Flag a stored non-ASCII key on page load, as for an unreadable one. `MealieSettingsView` and
  `ProviderView` would gain a `key_bad_characters` flag, and the initial status would read the
  C7 message. Optionally `active_name()` could treat such a key as AI off, or the run could add a
  note on the Search step (issues 1 and 2). This needs a decision amending the plan's choice.
- Add `TZ` to the README environment table, the `docker run` examples
  (`-e TZ=Australia/Sydney`) and `.env.example` (issue 3).

## Test Coverage Review

Every criterion has a test that would fail without the change:
- **AT-046, Sydney.** Before the change, `today()` returned 2026-12-03, so `start` would be
  2026-12-04. The UTC case guards against a regression.
- **The three-zone clock unit test.** It fails on the old `now().date()` for Sydney and Los
  Angeles.
- **The packaging test.** It fails without the Dockerfile line and the compose entry.
- **The Mealie integration and acceptance tests.** Before the change, `MealieClient` was built
  with the bad key, and httpx's header encoding raised, which gave a 500 in `TestClient`.
- **The provider tests.** Before the change, the factory was called, so `key_checks` or
  `factory_calls` would be non-empty. `test_a_stored_non_ascii_key_gives_no_finder_or_classifier`
  uses factories that raise.
- **`test_stored_non_ascii_key_counts_as_not_connected`.** It asserts `connection() is None`
  directly.

What the tests also check:
- The bad key is built with `chr(0x201D)` throughout, so the source has no ambiguous characters.
- The tests that set `TZ` restore it and call `time.tzset()` after the monkeypatch context
  exits, so no zone leaks into later tests.
- The acceptance assertions are unchanged; only the skip lines were removed.

Gaps, all non-blocking:
- No test drives a plan run (sync or HTMX) with a stored non-ASCII provider key to pin the
  skipped-search behaviour in finding 1. Service-level `finder()` and `classifier()` returning
  None is tested.
- No test renders `GET /settings` with a stored non-ASCII key (the masked display the plan's
  Risks mention).
- Provider Check key with a stored bad key is covered at service level
  (`test_check_key_refuses_a_non_ascii_key_before_building_an_adapter`, blank typed) and through
  Change model at route level. There is no route-level Check key test with a blank field over a
  stored bad key. It uses the same code path.
