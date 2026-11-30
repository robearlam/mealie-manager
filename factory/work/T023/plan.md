# T023 Plan: Mealie settings and library hardening

Run: RUN-2026-11-30-T023-PLAN. Task: `factory/backlog/tasks/T023-mealie-settings-and-library-hardening.md` (Epic E2, Milestone M2, depends on T010).

## Goal

Fix the non-blocking defects left by T003, T004 and T008 before M2 adds more callers. A malformed Mealie URL gives the unreachable message instead of a 500. A 3xx answer from Mealie gets its own clearer message. The settings check resolves the key once. A library refresh survives one bad recipe. The shared messages live in a module that `services/` may import, and a test keeps `services/` and `domain/` from importing `web`. The plan form and the plan page share one integer parser that accepts only ASCII digits. `PlanService` takes its client as a required argument. No other user-visible wording changes.

## Acceptance Criteria

1. Saving or testing Mealie settings with base URL `http://[abc` (bad IPv6) or `http://host:notaport` (bad port) answers 200 with `Could not reach Mealie at <url>` in `data-testid="mealie-status"`, and nothing is saved. A unit test on the service covers both URLs. Mealie errors such as decoding failures (`httpx.RequestError`) map the same way.
2. A Mealie 3xx reply is not followed. The settings test shows `Mealie redirected the request (<status>) — check the URL, including http or https` and no other text changes. The unreachable, auth, version and API-error texts stay as they are.
3. `MealieSettingsService._check` returns the resolved key together with the result, and `save()` encrypts that key without calling `_resolve_key` a second time. Each Mealie error message is defined once, in its exception class. `user_message` returns that same text.
4. A refresh over three recipes where one list entry is malformed caches the other two, logs a warning naming the problem, and reports it in `LibraryService.problems` (a tuple of strings).
5. A refresh where one recipe's detail fetch fails with a non-auth `MealieApiError` caches the others, keeps that recipe's previous cached row unchanged (or leaves it uncached when it had none), logs a warning and reports it in `problems`. Auth and unreachable errors still fail the whole refresh and keep the old cache (existing behaviour and test).
6. `problems` is empty after a clean refresh and is reset at the start of each refresh.
7. The message constants live in `src/mealie_manager/messages.py`. No module under `services/` or `domain/` imports `mealie_manager.web`. An automated test fails if one does, by parsing each module's imports with `ast`.
8. `+5`, `-5`, ` 5 ` with inner spaces, `٣` (Arabic-Indic digit) and `５` (full-width) are rejected by the plan form's `days` and `people` fields and by the planning form's integer fields, with the existing range messages. `7` and ` 7 ` (surrounding whitespace) are still accepted. `GET /` falls back to the defaults for the same inputs.
9. `NO_RECIPE_SLOT` sits above the F12 comment in the messages module, under the plan form group. `PlanService.__init__` has no default for `client` (the type stays `MealieClient | None`).
10. All existing acceptance tests pass unchanged. `factory/validate all` passes.

PRD acceptance tests turned on: none (task says "Acceptance tests: None"). No `@pytest.mark.skip` marker is removed.

## Design

### UI

No page or markup changes. The only user-visible text change is the redirect message shown in the existing `mealie-status` element.

### HTTP routes

No new routes. `POST /settings/mealie` and `/settings/mealie/test` keep their contract: 200 re-render with a status message for a failed connection, 422 for field validation errors.

### Data model

None. No migration.

### Integration contracts

- `MealieRedirectError(MealieError)` is new in `clients/mealie.py`. It takes the status. Message: `Mealie redirected the request ({status}) — check the URL, including http or https`. Raised for any 3xx in `_get_json`, `_post` and `delete_mealplan_entry`. The client never follows redirects (httpx default, and the plan adds a test).
- `RecipePage` gains `skipped: int = 0`, the count of list entries `list_recipes` dropped as malformed. No new Mealie endpoint, so no `FakeMealie` handler or contract test is added. The existing contract tests for `list_recipes` stay valid.
- `FakeMealie` gains a way to script a malformed list entry and a failing detail fetch, and a way to answer 3xx. See the Test Plan.

## Approach

Files and what changes:

- `src/mealie_manager/messages.py` (new). The whole content of `web/messages.py` moves here with its module docstring and `noqa`. Add the new `MEALIE_REDIRECT` text only if one definition per message allows it (see Decisions: it stays on the exception). Move `NO_RECIPE_SLOT` into the plan form group. Drop the `SAVE_STALE_LEFT` re-export, which nothing uses. `services/save.py` keeps its own `STALE_LEFT`.
- `src/mealie_manager/web/messages.py` is deleted. Importers change to `mealie_manager.messages`: `services/library.py`, `services/settings.py`, `web/forms.py`, `web/routes/auth.py`, `web/routes/pages.py`, `web/routes/settings.py`, and the two tests that import it (`tests/integration/test_site_rules_routes.py`, `tests/integration/test_settings_routes.py`). Acceptance tests do not import it. Grep for any other user before deleting.
- `src/mealie_manager/clients/mealie.py`:
  - Each error class builds its text once. `user_message` returns `str(self)`. The base `MealieError.user_message` also returns `str(self)` when it has args, else `Mealie returned an error`. Check `MealieNotConnectedError` in `services/library.py`, which passes its text as the argument, so it can drop its override.
  - Add `MealieRedirectError`.
  - A private `_check_status(response)` raises auth, redirect or API errors. `_get_json`, `_post` and `delete_mealplan_entry` use it (delete keeps its 404 early return).
  - `list_recipes` maps each item with a try/except `MealieApiError`, counts the skipped ones and returns them in `RecipePage.skipped`. A body that is not a dict with `items` list and `total_pages` int still raises, because paging cannot continue without it.
- `src/mealie_manager/domain/models.py`: add `skipped: int = 0` to `RecipePage`.
- `src/mealie_manager/services/settings.py`:
  - Build the client inside the `try`. Catch `MealieError` as now, and add `except (httpx.InvalidURL, httpx.RequestError)` returning `MealieUnreachableError(base_url).user_message`. `httpx.InvalidURL` is not a `RequestError` subclass, so both are listed.
  - `_check` returns a small frozen dataclass `_Checked(result, key)`, with `key` None when the check failed. `test()` returns `.result`. `save()` uses `.key` and drops its call to `_resolve_key`.
- `src/mealie_manager/services/library.py`:
  - Add `self.problems: tuple[str, ...] = ()` and a module logger. `refresh()` resets it, adds a problem string (`"Skipped a recipe the list could not read"` per skipped list entry count, and `"Skipped <name>: Mealie returned an error (<status>)"` per failed detail) and logs a warning for each. The strings contain no key or URL.
  - `_list_all` returns the summaries and the skipped count.
  - The detail fetch runs through a helper returning either the detail or the `MealieApiError`. Only `MealieApiError` is caught. `MealieAuthError` and `MealieUnreachableError` propagate through `pool.map`. A failed item is not upserted, so its cached row stays, and `delete_missing` still uses the full summary id set so the row is not purged.
  - The existing "one `commit` at the end" rule stays.
- `src/mealie_manager/web/forms.py`: add a public `parse_ascii_int(value: object) -> int | None` that strips surrounding whitespace, accepts only `str.isascii()` and `str.isdigit()` input (so no sign, no inner spaces), and returns None otherwise. `_bounded_int` and `_parse_seed` call it. `int()` stays the converter after the ASCII check, which avoids `int()` accepting `+5`, `٣` and `1_000`. The `1_000` underscore case is rejected too because `isdigit` is false for `_`.
- `src/mealie_manager/web/routes/pages.py`: `_in_range` uses `parse_ascii_int` from `web.forms` and keeps its default fallback.
- `src/mealie_manager/services/planning.py`: remove `= None` from `client`. `web/deps.py` and `tests/integration/test_plan_leftovers.py` already pass it positionally. Grep for other constructions.
- `tests/unit/test_import_direction.py` (new): walk `src/mealie_manager/services` and `src/mealie_manager/domain`, parse with `ast`, collect `import`/`from` targets (including relative imports resolved by level), and assert none is `mealie_manager.web` or starts with `mealie_manager.web.`. Also assert the walk found files, so a moved directory cannot make the test pass vacuously.

Layering after the change: `messages` is a top-level module with no imports, so `web`, `services` and `clients` may all import it.

## Slices

1. Move messages: create `messages.py`, update importers, delete `web/messages.py`, move `NO_RECIPE_SLOT`, and add the import-direction test. Lint, typecheck and the existing suite pass.
2. Shared integer parsing in `web/forms.py` and `pages.py`, with unit tests.
3. `PlanService` client required.
4. Client error cleanup: one definition per message, `MealieRedirectError`, `_check_status`. Unit tests.
5. Settings check: client built inside `try`, `httpx` errors mapped, `_check` returns the key, `save()` resolves once. Tests.
6. Library hardening: `RecipePage.skipped`, `list_recipes` skip, `LibraryService.problems`, detail-fetch skip. `FakeMealie` helpers. Tests.
7. `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1 | `tests/integration/test_settings_service.py`: parametrised over `http://[abc` and `http://host:notaport`, for `test()` and `save()`: result not ok, message `Could not reach Mealie at <url>`, nothing stored (`view().base_url == ""`). `tests/integration/test_settings_routes.py`: POST `/settings/mealie` with `http://[abc` returns 200 with the text in `mealie-status`, no stored connection. A unit test makes the transport raise `httpx.DecodingError` and expects the unreachable message. |
| 2 | `tests/unit/test_mealie_client.py`: a scripted 301 and a 307 on `about()` raise `MealieRedirectError` and the transport sees exactly one request (not followed). Settings service test: the message equals the redirect text. A test that 401, 500 and unreachable messages are unchanged already exists. |
| 3 | Settings service test: spy on `_resolve_key` (count calls) during `save()` with a blank key and a stored key, expecting one call. A unit test asserts `str(exc) == exc.user_message` for each `MealieError` subclass. |
| 4 | `tests/unit/test_mealie_client.py`: replace the three malformed-item rows of `test_list_recipes_malformed_body_is_api_error` (the cases with `items` entries missing `id`, `slug` or `name`, and `"x"`) with a new test that one bad entry out of three gives two items and `skipped == 1`. The rows for a missing or wrong-typed `items` or `total_pages` stay. `tests/integration/test_library_service.py`: `FakeMealie` lists three recipes with one malformed. After refresh, 2 cached, `problems` has one entry, a warning is logged (`caplog`). |
| 5 | Library test: one recipe's detail answers 500. Refresh caches the others. Variant: the recipe was cached earlier, then Mealie changes `date_updated` and the detail 500s: the cached row is unchanged and still returned. Wrong key and unreachable still raise (existing tests keep passing). |
| 6 | Library test: a clean refresh after a bad one has empty `problems`. |
| 7 | `tests/unit/test_import_direction.py`, plus a self-check that a synthetic source string importing `mealie_manager.web.x` is flagged by the same helper. |
| 8 | `tests/unit/test_forms.py` (extend or add): parametrised `+5`, `-5`, `٣`, `５`, `1_000`, `5 5` rejected for `days`, `people`, `no_repeat_days` and `suggestion_count` with the exact range message; `7` and ` 7 ` accepted. Seed `+5` falls back to None. An integration test on `GET /?days=%2B5&people=%D9%A3` shows defaults 7 and 2 in the form. |
| 9 | `PlanService(session, library, clock)` raises `TypeError` (unit test). A grep in review confirms every construction passes a client. |
| 10 | `factory/validate all`. |

## Risks

- `RecipePage` is a frozen slots dataclass with other callers (contract tests build it through the client only). The default `skipped=0` keeps constructors valid.
- Threaded detail fetches: the helper must not swallow `MealieAuthError` or `MealieUnreachableError`, or a wrong key would look like a clean empty refresh. A test pins this.
- A 3xx on `/api/app/about` is plausible behind a reverse proxy that upgrades http to https. The new message must tell the user that, without saying where it redirects, so nothing leaks from a `Location` header.
- Moving the messages module touches many imports. A stray `web.messages` import fails at collection, which makes it easy to spot.
- The import-direction test also covers `domain/`. It must pass today. If it finds an existing violation other than the two known imports, fix that import and note it in the Decisions.
- `tests/integration/test_settings_routes.py` and `test_site_rules_routes.py` change an import line only. Acceptance tests are untouched.

## Decisions

- Messages move to `src/mealie_manager/messages.py` (top level, not `services/` or `domain/`) — every layer may import a module with no imports of its own, and `web/messages.py` is deleted rather than kept as a re-export so there is one definition path.
- The unused `SAVE_STALE_LEFT` re-export is dropped — it was the only reason `web/messages.py` imported from `services/`, and nothing reads it.
- The redirect text is `Mealie redirected the request ({status}) — check the URL, including http or https` and lives on `MealieRedirectError` — the task asks for a clearer message without following it, and the likely cause is an http-to-https upgrade.
- One definition per Mealie error message means each exception builds its text once and `user_message` returns `str(self)` — this removes the duplicated f-strings without moving texts out of the client, which ADR-005 keeps self-contained.
- `httpx.InvalidURL` and `httpx.RequestError` are mapped in the settings service, not wrapped in the client constructor — the task puts the fix in the settings check, and `MealieClient` stays a thin wrapper.
- A skipped recipe is reported through `LibraryService.problems` and a warning log, and `refresh()` keeps returning the recipe tuple — callers in `PlanService` need no change, and the task asks only to skip, log and report.
- Only `MealieApiError` from a detail fetch is skipped — an auth or unreachable error means every other fetch would fail too, and a half-cached library hides a wrong key.
- Malformed list entries are skipped inside `list_recipes` and counted in `RecipePage.skipped` — the raw JSON must not leave the client, and a malformed entry cannot become a `RecipeSummary`. This changes three rows in an existing unit test, which asserted that a bad entry fails the page.
- A skipped recipe keeps its stale cached row — `delete_missing` uses the full Mealie id set, so a transient detail error does not erase a recipe the planner already knows.
- Integer parsing accepts only ASCII digits after trimming surrounding whitespace, so `+5`, `-5`, `٣`, `５` and `1_000` are rejected — `int()` accepts all of them. A negative sign is rejected as before by the range check, and now earlier.
- `parse_ascii_int` lives in `web/forms.py` and `pages.py` imports it — both callers are in `web/`, and the domain has no integer-form concern.
- `PlanService.client` stays typed `MealieClient | None` and loses only its default — the task says required, and the not-connected case still passes None explicitly.
- The import-direction test uses `ast`, not a regex or an import-linter dependency — no new dependency is allowed without an ADR reason.
