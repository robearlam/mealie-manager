# Decisions

## T019 Plan (RUN-2026-12-01-T019-PLAN)

- T019 (RUN-2026-12-01-T019-PLAN): Approve and auto-import share one `_import_and_apply` path; auto-import stores the row `pending`, imports, then sets `auto_imported` — reuses `_apply` and the row fields unchanged.
- T019 (RUN-2026-12-01-T019-PLAN): A failed allow-listed import deletes the suggestion row, logs a warning and continues with the next URL — the task says drop with a logged reason, not queue.
- T019 (RUN-2026-12-01-T019-PLAN): `test_f09_imported_recipe_has_its_fetched_source_url` is enabled here and AT-012 set `enabled = true` — T018 deferred that test to this task.
- T019 (RUN-2026-12-01-T019-PLAN): An auto-imported recipe that cannot be placed keeps status `auto_imported`; its message goes into the discovery status — avoids a new status value or migration.
- T019 (RUN-2026-12-01-T019-PLAN): Label text "Auto-imported (site is on your allow list)" — PRD gives no wording; `data-testid="suggestion-state"` reused.
- T021 (RUN-2026-12-01-T021-PLAN): No `HX-Trigger` or multi-fragment response; approve and deny keep targeting `#plan-grid`, which already contains both the slot grid and the queue — one swap refreshes both.
- T021 (RUN-2026-12-01-T021-PLAN): "Denied one gone from the queue" is asserted as `data-status="denied"` with no Approve/Deny buttons left, because the template keeps decided rows with a state label — changing that is a UI change beyond this task.
- T021 (RUN-2026-12-01-T021-PLAN): The browser test leaves the plan form at its defaults — each field change re-renders the form over HTMX and waiting on it needs `networkidle`, which the task forbids.
- T021 (RUN-2026-12-01-T021-PLAN): Template changes are made only if the browser run exposes a defect, each with an integration test; none is expected.

## T022 Plan (RUN-2026-12-01-T022-PLAN)

- T022 (RUN-2026-12-01-T022-PLAN): The human CI edit and the contract run (PR #11) are already in the tree (`ci.yml` has the mealie service, wait step, `MEALIE_TEST_REQUIRED`, docker job; ADR-005 and `FakeMealie` paths agree), so there is no blocker and no further client or fake change is planned.
- T022 (RUN-2026-12-01-T022-PLAN): `test_ci_pins_...` lives in `tests/unit/test_packaging.py` and reads `ci.yml` and `docker-compose.yml` with regexes — no PyYAML dependency, as with the other packaging tests.
- T022 (RUN-2026-12-01-T022-PLAN): The uv image is pinned to the exact version of the uv in use when Build runs (`uv --version`), as `ghcr.io/astral-sh/uv:<x.y.z>`; a test rejects `latest` and an unversioned tag.
- T022 (RUN-2026-12-01-T022-PLAN): The `networkidle` wait is replaced by marking `#plan-form` with a `data-stale` attribute before the field commits, then expecting that element to have no marker — htmx's outerHTML swap replaces the node, so the marker disappearing is an element-level signal of the swap.
- T022 (RUN-2026-12-01-T022-PLAN): A unit test greps `tests/browser/` for `networkidle` so it cannot return.
- T022 (RUN-2026-12-01-T022-PLAN): T015's unverified real-Mealie success shapes (scrape servings, slug, 400, 409) are not testable here, because v2.8.0 refuses every address the fixture server could have; ADR-005 already records the refusal. They are left as a documented limit, not new work.
- T022 (RUN-2026-12-01-T022-PLAN): README bind-mount note says to `chown 10001:10001` the host directory (the image's `app` uid); `.env.example` holds a placeholder key that the app's 32-character rule would reject, so it cannot be used by accident.

## T018 Plan (RUN-2026-11-30-T018-PLAN)

- T018 (RUN-2026-11-30-T018-PLAN): AT-013 test one (`test_f09_imported_recipe_has_its_fetched_source_url`) keeps its skip marker; AT-013 stays `enabled = false` until T019; the other two F09 tests and all four F07 tests are enabled — test one needs allow-list auto-import, which is T019's scope.
- T018 (RUN-2026-11-30-T018-PLAN): Approved recipes are applied to their slot through `PlanEditService.swap` — it already enforces the variety rule, recomputes leftovers and is not a Mealie write.
- T018 (RUN-2026-11-30-T018-PLAN): Placement validity is `placement_fits` (fill needs an empty slot, swap needs a cooked slot) plus the swap variety check; a NULL target or placement `none` means imported but unplaced.
- T018 (RUN-2026-11-30-T018-PLAN): Mealie import failure keeps the suggestion `pending` and answers 200 with the error text; unknown ids give 404; repeat or cross-state approve/deny make no write and show a status.
- T018 (RUN-2026-11-30-T018-PLAN): `SuggestionService` gets an injected `Clock` for `denied_at`; a re-run discovery pre-claims slots that already have a pending suggestion — avoids two suggestions for one slot.
- T018 (RUN-2026-11-30-T018-PLAN): Denied suggestions stay listed with a label; the denied-URL count reaches the settings templates via a router-level dependency like `set_ai_enabled` — avoids changing every `_settings_context` call.

## T018 QA (RUN-2026-11-30-T018-QA-REV2)

- T018 (RUN-2026-11-30-T018-QA-REV2): Deny returning 409 when Mealie is not connected is plan decision D6 (cannot occur once suggestions exist, as the connection can't be removed); spec question, non-blocking.
- T018 (RUN-2026-11-30-T018-QA-REV2): Double-approve race and import-succeeds-but-`get_recipe`-fails are accepted in the plan's Risks (Mealie's 409 is shown; the recipe appears on the next library refresh); non-blocking.
- T018 (RUN-2026-11-30-T018-QA-REV2): AT-013 is `enabled = true` in `acceptance.toml` by orchestrator decision while `test_f09_imported_recipe_has_its_fetched_source_url` stays skipped (supersedes the plan's D1 "enabled = false"); T019 must delete that marker.
- T018 (RUN-2026-11-30-T018-QA-REV2): Non-`MealieError` exceptions after the approve commit, same-URL pending rows on other plans staying approvable, and the per-request denied COUNT are non-blocking nits, grouped as one follow-up.

## T016 QA (RUN-2026-11-30-T016-QA)

- Correctness-pass findings on `place`/schema contradict recorded plan decisions and are non-blocking: `cooks` is the caller's list of other cooks of the suggested recipe (T017 must exclude the target slot's own date); swapping a leftover source is left to T018's recompute; `target_slot_id` SET NULL stays, so T018 must treat a fill/swap suggestion with a NULL target as unplaced.

## Decomposition (RUN-2026-11-29-PROJECT-DECOMP)

- **Feature 9 split across milestones.** The PRD's Delivery Milestones put feature 9 wholly in
  milestone 1. Its examples about an LLM reply with no URL and a failed test-scrape need web
  discovery, which is milestone 2. The library examples (planned recipes have Mealie ids) are in
  `test_f09_never_invent.py` (M1, AT-005); the web examples are in `test_f09_never_invent_web.py`
  (M2, AT-013). The milestone feature lists are otherwise unchanged.
- **Feature 12's web example moved.** The example about a web suggestion whose URL matches a
  recently planned recipe needs suggestions, so it lives in `test_f06_web_suggestions.py` (M2).
- **One acceptance test entry per PRD feature file**, each file holding one test per PRD example,
  so the test registry stays readable and a task enables whole files.
- **Acceptance tests read HTML with a small stdlib parser** in `tests/acceptance/helpers.py`, so
  they need no new dependency. The testing standard mentions bs4; T001 may add it, but these
  tests do not depend on it.
- **Health route.** The skeleton serves `/health`; the design standard says `/healthz`. T001
  moves it to `/healthz` and updates its test.

## T001 (RUN-2026-11-30-T001-PLAN)

- T001 (RUN-2026-11-30-T001-PLAN): First revision creates only `app_settings`, `plans`, `plan_slots`, `recipe_cache`; later tables come with their tasks — the task scope lists exactly these.
- T001 (RUN-2026-11-30-T001-PLAN): `password_version` column is added to `app_settings` in the first revision — ADR-008 requires it and T002 then needs no migration for it.
- T001 (RUN-2026-11-30-T001-PLAN): `Settings` validates the secret key (min 32 chars) and `create_app` raises a `ConfigError` with a readable message — one rule everywhere, no raw pydantic traceback.
- T001 (RUN-2026-11-30-T001-PLAN): `Overrides` is a typed frozen dataclass (`clock`, `mealie_transport`) rather than a dict — mypy strict; later tasks add fields.
- T001 (RUN-2026-11-30-T001-PLAN): `FakeMealie` registers only `GET /api/app/about` now; other endpoints come with the task adding the client method and contract test — testing standard.
- T001 (RUN-2026-11-30-T001-PLAN): `FixedClock` lives in `src/mealie_manager/clock.py` — the task scope names it there.
- T001 (RUN-2026-11-30-T001-PLAN): Only `respx` is added as a dev dependency, not `bs4` — acceptance helpers use a stdlib parser.
- T001 (RUN-2026-11-30-T001-PLAN): `/health` is removed with no redirect — the task requires `/healthz` to be the only health route.

## T001 QA (RUN-2026-11-30-T001-QA-REV2)

- T001 (RUN-2026-11-30-T001-QA-REV2): `SystemClock.today()` must return the server's local calendar date, not the UTC date. ADR-006 and intake ("dates are calendar dates in the server's local timezone") are binding and override the T001 plan's "`today()` is `now().date()` in UTC". `now()` stays timezone-aware UTC (ADR-004 "timestamps as UTC"). This is fixed in the T001 follow-up, and must land before or with T004, which first uses `clock.today()` for the default plan start.
- T001 (RUN-2026-11-30-T001-QA-REV2): The unconditional nav and the `POST /logout` form in `base.html` are not a T001 defect. The design standard says every page extends `base.html` with Plan, Settings and Log out. ADR-008 sets CSRF protection as `SameSite=Strict` plus an `Origin` check, with no per-form tokens, and T002 owns that check and the `/logout` route. If T002 hides the nav on `setup` and `login`, it does so in its own templates or with a block override in `base.html`.
- T001 (RUN-2026-11-30-T001-QA-REV2): No coordination between concurrent migration runs is needed. ADR-001 runs a single uvicorn worker and ADR-004 says one process.

## T002 (RUN-2026-11-30-T002-PLAN)

- T002 (RUN-2026-11-30-T002-PLAN): Setup and login both log the user in and redirect to `/` — acceptance tests call `set_password` and expect `/settings` to be 200 straight away.
- T002 (RUN-2026-11-30-T002-PLAN): 422 messages are `Enter a password` and `Passwords don't match`, with no minimum length — the PRD gives no wording or policy beyond empty or mismatched.
- T002 (RUN-2026-11-30-T002-PLAN): `POST /setup` stores the hash with an atomic `UPDATE ... WHERE admin_password_hash IS NULL` — stops a concurrent or repeated setup overwriting the password.
- T002 (RUN-2026-11-30-T002-PLAN): `POST /logout` is public and idempotent — a second logout redirects to `/login` and not an error.
- T002 (RUN-2026-11-30-T002-PLAN): `require_login` raises `LoginRedirect`, handled by one app exception handler — a dependency cannot return a response, and the HTMX 204 plus `HX-Redirect` variant lives in one place.
- T002 (RUN-2026-11-30-T002-PLAN): Guarded routers are the default in `main.py`, public ones are listed by hand, and a structural test checks every non-public route carries `require_login` — a forgotten guard becomes a test failure.
- T002 (RUN-2026-11-30-T002-PLAN): Add `argon2-cffi` and `itsdangerous` — ADR-004 names argon2-cffi, and ADR-008's `SessionMiddleware` needs itsdangerous.
- T002 (RUN-2026-11-30-T002-PLAN): HKDF is implemented with stdlib `hmac` in `security.py` (`derive_key`) — avoids adding `cryptography` before T003 needs Fernet.
- T002 (RUN-2026-11-30-T002-PLAN): The Origin/Referer CSRF check lives in T002 and allows requests with neither header — T001 QA assigned it here, and `SameSite=Strict` covers non-browser clients per ADR-008.
- T002 (RUN-2026-11-30-T002-PLAN): `GET /plans/{plan_id}` returns 404 when logged in — no plans exist until T004; only the guard is needed now.
- T002 (RUN-2026-11-30-T002-PLAN): The nav is hidden on `setup` and `login` via a `nav` block override in `base.html` — allowed by T001 QA, and `test_web_shell.py` keeps passing.

## T002 QA (RUN-2026-11-30-T002-QA)

- T002 (RUN-2026-11-30-T002-QA): Open `/setup` with no setup token is the specified behaviour (PRD F11 "first visit asks for a password", ADR-008 access rule), not a defect. A deployer exposing a fresh instance to an untrusted network should set the password first; T010's README should say so. Any setup token would need an ADR-008 amendment and is not in scope.
- T002 (RUN-2026-11-30-T002-QA): Login throttling is not in the PRD or ADR-008, so its absence is not a defect against the spec. Argon2id with defaults limits guess rate. It is recorded as a non-blocking hardening follow-up, and any lockout design needs an ADR-008 amendment first.
- T002 (RUN-2026-11-30-T002-QA): `https_only=False` (no `Secure` flag) is mandated by ADR-008 ("self-hosted behind optional TLS"). The cookie is `SameSite=Strict` and `HttpOnly`. A cookie-secure option would need an ADR-008 amendment; T010's README should recommend serving over TLS.

## T003 Plan (RUN-2026-11-30-T003-PLAN)

- T003 (RUN-2026-11-30-T003-PLAN): Connection results (success or failure) respond 200 and only invalid fields respond 422 — a failed connection is a result, not a malformed request.
- T003 (RUN-2026-11-30-T003-PLAN): Both Mealie settings POSTs render in place (partial for HTMX, full page otherwise) and do not redirect — the acceptance tests read `mealie-status` from the POST response and `TestClient` follows redirects.
- T003 (RUN-2026-11-30-T003-PLAN): `GET /settings` makes no Mealie call and never says "Connected" — the F01 test forbids a stale "Connected" and page loads stay offline-safe.
- T003 (RUN-2026-11-30-T003-PLAN): A blank `api_key` means "use the stored key" when one is readable — key inputs always render empty, so otherwise changing only the URL would need the key retyped.
- T003 (RUN-2026-11-30-T003-PLAN): `security.encrypt` and `decrypt` take `secret_key` as an explicit first argument — the coding standard bans module-level singletons.
- T003 (RUN-2026-11-30-T003-PLAN): `mask` returns `••••` alone for keys of 4 characters or fewer — showing the last 4 of a short key would reveal it all.
- T003 (RUN-2026-11-30-T003-PLAN): A Mealie version that cannot be parsed is accepted and only a parsed major below 2 is rejected — nightly builds report odd strings and ADR-005 rejects only major < 2.
- T003 (RUN-2026-11-30-T003-PLAN): The version is shown as Mealie reports it, with no added `v` — real Mealie versions already start with `v`.
- T003 (RUN-2026-11-30-T003-PLAN): Other Mealie failures show "Mealie returned an error (<status>)", and 403 is shown as the PRD's "(401)" rejection — the PRD is silent on other errors and gives one rejection string.
- T003 (RUN-2026-11-30-T003-PLAN): Validation messages are "Enter the Mealie URL", "Enter a URL starting with http:// or https://" and "Enter the API key" — the PRD gives no wording.
- T003 (RUN-2026-11-30-T003-PLAN): The stored base URL is trimmed, loses trailing slashes and keeps any path — supports a sub-path deployment and makes "https://x/" and "https://x" one setting.
- T003 (RUN-2026-11-30-T003-PLAN): The contract conftest cleanup snapshots ids before each test and deletes only newly created recipes, meal plans and lists — it never touches pre-existing data.
- T003 (RUN-2026-11-30-T003-PLAN): `test_fake_mealie.py` changes its unknown-endpoint path from `/api/recipes` to `/api/households/mealplans` — `/api/recipes` becomes a known endpoint.
- T003 (RUN-2026-11-30-T003-PLAN): Add `cryptography` with `uv add` for Fernet — ADR-001 lists it and ADR-004 requires Fernet; HKDF stays the stdlib implementation.

## T003 QA (RUN-2026-11-30-T003-QA)

- T003 (RUN-2026-11-30-T003-QA): A blank `api_key` keeps reusing the stored key for whatever URL is submitted, including a changed host. Criterion 6 and the T003 plan decision exist so the user can change only the URL without retyping the key. The only actor is the authenticated single admin, and the POST is CSRF-checked (ADR-008). Tying reuse to the saved URL would need a PRD/plan change and is not a defect.
- T003 (RUN-2026-11-30-T003-QA): The decision to accept an unparseable Mealie version stands. A false "Connected" would also need the bearer key accepted and an integer `total` from `/api/recipes`, and ADR-005 rejects only a parsed major below 2.
- T003 (RUN-2026-11-30-T003-QA): `mask` keeps showing `••••` plus the last 4 for any secret longer than 4 characters, as the design standard requires. Real Mealie API tokens are long, so a 5-character key revealing 4 characters is accepted.
- T003 (RUN-2026-11-30-T003-QA): Validation failures keep the 422 status (design standard). The HTMX forms must therefore be configured to swap 422 responses (htmx 2 does not swap 4xx by default). The fix belongs in `base.html`'s htmx config, not in changing the status to 200.

## T004 Plan (RUN-2026-11-30-T004-PLAN)

- T004 (RUN-2026-11-30-T004-PLAN): Mealie failure during `POST /plans` responds 200 and re-renders the form with `plan-status`, creating no plan — matches T003's rule that a failed connection is a result, not a malformed request.
- T004 (RUN-2026-11-30-T004-PLAN): Messages the PRD does not give are `Must be between 1 and 14`, `Must be between 1 and 12`, `Enter a valid date`, `Next day's lunch needs lunch selected`, `Choose where leftovers go`, `Connect Mealie in Settings first` — follows the PRD's `Must be between 0 and 365` style.
- T004 (RUN-2026-11-30-T004-PLAN): A past start date is allowed — the PRD only sets a default.
- T004 (RUN-2026-11-30-T004-PLAN): `GET /` never returns 422 and falls back to defaults on bad query values — it is an HTMX re-render, not a submission.
- T004 (RUN-2026-11-30-T004-PLAN): Defaults on `GET /` apply only when the query has neither `meals` nor `start`, so unchecking every meal stays unchecked on re-render.
- T004 (RUN-2026-11-30-T004-PLAN): A stored key that cannot be decrypted counts as "not connected" for plan creation — the settings page already shows the unreadable-key message.
- T004 (RUN-2026-11-30-T004-PLAN): The plan form submits normally, and only the dependent-radio re-render uses HTMX — success is a redirect to another page.
- T004 (RUN-2026-11-30-T004-PLAN): The plan grid is one `<table>` styled as stacked cards on mobile — avoids duplicate `data-testid`s from separate desktop and mobile markup.
- T004 (RUN-2026-11-30-T004-PLAN): The client returns raw `IngredientLine`s and `domain/ingredients.py` computes keys in the library service — keeps the client JSON-only and the domain pure.
- T004 (RUN-2026-11-30-T004-PLAN): Ingredient text fallback order is `note`, `display`, `originalText`, with parenthetical text and a leading "of" removed — Mealie puts unparsed text in `note`.
- T004 (RUN-2026-11-30-T004-PLAN): `Slot` and `build_slots` live in `domain/slots.py` — `planner.py` belongs to T005.
- T004 (RUN-2026-11-30-T004-PLAN): `LibraryService.refresh` returns the cache as `Recipe` objects — T005 reads them and the service tests use them.
- T004 (RUN-2026-11-30-T004-PLAN): `FakeMealie.add_recipe` gains an optional `foods` keyword to exercise parsed food names — the documented signature is unchanged.
- T004 (RUN-2026-11-30-T004-PLAN): The seed is drawn in `PlanService.create` with `secrets.randbits(32)` and an explicit form seed is stored as given — ADR-006.

## T004 QA (RUN-2026-11-30-T004-QA)

- T004 (RUN-2026-11-30-T004-QA): The correctness-pass note that a Mealie refresh failure returns 200 while validation errors return 422 is not a defect. The recorded Plan decision stands: a failed Mealie connection is a result, not a malformed request, and the form is re-rendered with `plan-status`.
- T004 (RUN-2026-11-30-T004-QA): One malformed recipe raising `MealieApiError(200)` and aborting the refresh matches the plan's design, so it is non-blocking. Per-recipe tolerance is a follow-up, not a reason to send the task back.

## T005 Plan (RUN-2026-11-30-T005-PLAN)

- T005 (RUN-2026-11-30-T005-PLAN): The planner sorts recipes by id before indexing — the result then depends only on the seed and library content, not on cache row order.
- T005 (RUN-2026-11-30-T005-PLAN): The first dive is exempt from node and time budgets — a full plan always exists, even with `max_nodes=1`.
- T005 (RUN-2026-11-30-T005-PLAN): `plan_meals` takes `monotonic` as a keyword defaulting to `time.monotonic`, and the service does not inject it — ADR-006 asks for an injectable clock, and budgets are tested at planner level.
- T005 (RUN-2026-11-30-T005-PLAN): Staples are normalised by `staple_set` (strip, lowercase, collapse whitespace) — ADR-006 says "same normalisation" as ingredient keys.
- T005 (RUN-2026-11-30-T005-PLAN): `PlanRepository.add` takes `PlannedSlot`s so a plan is stored in one pass — avoids a second update call per slot.
- T005 (RUN-2026-11-30-T005-PLAN): The T004 route test that expected an all-empty plan is updated, not kept — its all-empty result was a placeholder for this task.
- T005 (RUN-2026-11-30-T005-PLAN): No symmetry breaking between interchangeable slots — variety (T006) and leftovers (T007) make slot order matter, and PRD-sized examples stay exact.
- T005 (RUN-2026-11-30-T005-PLAN): The variety-rule amendment (`x - c >= N`) is left to T006 — the task scope has no history or spacing.

## T005 QA (RUN-2026-11-30-T005-QA)

- T005 (RUN-2026-11-30-T005-QA): The correctness-pass note that the 5 s wall-clock budget can make seeded plans differ on large libraries is not a defect. Criterion 7 and ADR-006 specify the time budget, and small libraries finish exhaustively. Non-blocking spec question.
- T005 (RUN-2026-11-30-T005-QA): The real-clock bound in `test_planner_performance.py` is kept. The testing standard and plan criterion 8 explicitly require a wall-clock check, which overrides the general AGENTS.md no-real-clock rule for this one test. Non-blocking.

## T006 Plan (RUN-2026-11-30-T006-PLAN)

- T006 (RUN-2026-11-30-T006-PLAN): One `last_cook` date per recipe (the latest of history and in-plan cooks) feeds a single `is_allowed(last, day, n)` rule — cooks only move forward in slot order, so the latest cook is the only one that can block.
- T006 (RUN-2026-11-30-T006-PLAN): `plan_meals` gains keyword-only `no_repeat_days=0` and `last_cooked=None`, and the candidate list is built in the same order as before — T005 unit tests and seeded results stay unchanged.
- T006 (RUN-2026-11-30-T006-PLAN): No history fetch when N is 0 or 1 — the window `start-N+1 .. start-1` is empty for N=1, and the task only names N=0, so skipping both saves a Mealie call with no change in outcome.
- T006 (RUN-2026-11-30-T006-PLAN): `MealieClient.mealplans(start, end)` pages with `perPage=100` and `total_pages`, returns every entry (notes too) as `MealplanEntry`, and `domain/variety.py` drops the entries without a `recipe_id` — the client stays a thin translator and the PRD rule lives in the domain.
- T006 (RUN-2026-11-30-T006-PLAN): `PlanService` receives the `MealieClient` directly for the history read, rather than widening `LibraryService` — the library service is about the recipe cache.
- T006 (RUN-2026-11-30-T006-PLAN): `POST /settings/planning` follows the Mealie form pattern: 200 full page or partial with `planning-status`, 422 re-render with `error-<field>`. The PRD's `Must be between 0 and 365` is verbatim.
- T006 (RUN-2026-11-30-T006-PLAN): `suggestion_count` is validated 0-10 with `Must be between 0 and 10` and the saved message is `Planning settings saved` — the PRD gives no wording; both follow the style of the plan form's range messages.
- T006 (RUN-2026-11-30-T006-PLAN): Staples are stored normalised (strip, lowercase, collapse spaces), de-duplicated and in entry order, and displayed one per line — the planner already compares normalised values.
- T006 (RUN-2026-11-30-T006-PLAN): A non-numeric `no_repeat_days` or `suggestion_count` gets the same range message as an out-of-range one — one message per field, as the plan form does for `days`.
- T006 (RUN-2026-11-30-T006-PLAN): No schema change — `app_settings.no_repeat_days`, `suggestion_count` and `staples` already exist in revision 0001.

## T007 Plan (RUN-2026-11-30-T007-PLAN)

- T007 (RUN-2026-11-30-T007-PLAN): A leftover row stores the source recipe's id and name plus `leftover_of_slot_id`, and "Leftovers: " is added at render — one source of truth, no schema change.
- T007 (RUN-2026-11-30-T007-PLAN): The "serves S, cooking for P" note is computed at view time from the cached library and not stored — avoids a migration; shown only when 0 < servings < people.
- T007 (RUN-2026-11-30-T007-PLAN): `plan_meals` gains keyword-only `people=1` and `leftovers=NONE` — T005/T006 callers and seeded results stay unchanged.
- T007 (RUN-2026-11-30-T007-PLAN): Leftover placement happens inside the search at each assignment and is undone on backtrack — ADR-006 requires the search to see it at once.
- T007 (RUN-2026-11-30-T007-PLAN): The `next_day_lunch`-needs-lunch validation was delivered and tested in T004, so T007 adds no code for it.
- T007 (RUN-2026-11-30-T007-PLAN): Leftover slots never set `last_cook`; the variety rule stays the amended `x - c >= N` for history and in-plan alike (checkpoint carry-forward).

## T009 Plan (RUN-2026-11-30-T009-PLAN)

- T009 (RUN-2026-11-30-T009-PLAN): Save responds 200 with the rendered page, not a 303 — the acceptance test expects 200 and the transient list result and re-save warning need the same response.
- T009 (RUN-2026-11-30-T009-PLAN): Plan status is `partial` when any entry failed or the list step failed, else `saved` — the PRD names no state for a list failure and the user must see an incomplete save.
- T009 (RUN-2026-11-30-T009-PLAN): The list holds only recipes whose own entry saved, each distinct recipe once — the list should match what was actually put in the meal plan.
- T009 (RUN-2026-11-30-T009-PLAN): A plan with no writable slots does nothing and stays `draft` — an empty shopping list would be noise.
- T009 (RUN-2026-11-30-T009-PLAN): Any `MealieError` on an entry is recorded as that slot's failure and the loop continues — one rule for every error, and no early exit that hides later slots.
- T009 (RUN-2026-11-30-T009-PLAN): Empty slots keep `save_status` `pending` and show no result element — they have no write to report.
- T009 (RUN-2026-11-30-T009-PLAN): A re-save overwrites each slot's `save_status` and `save_error` — the columns describe the latest attempt and no history table exists.
- T009 (RUN-2026-11-30-T009-PLAN): The re-save warning comes from the persisted plan status, so it survives a reload — no transient flag.
- T009 (RUN-2026-11-30-T009-PLAN): Add-recipe-to-list uses `POST .../shopping/lists/{id}/recipe/{recipe_id}` with `recipeIncrementQuantity: 1` — Mealie's documented form; the contract test confirms it against the pinned image and ADR-005's shorter path is a "confirm" placeholder.
- T009 (RUN-2026-11-30-T009-PLAN): The list name is built by a pure helper `shopping_list_name(start, end)` in `domain/` — the en dash and ISO format are unit-tested once.
- T009 (RUN-2026-11-30-T009-PLAN): Leftover slots are written as `entryType` = meal, `title` "Leftovers: <name>", no `recipeId`; a leftover with no stored name is recorded as failed ("Missing recipe name") — avoids a note titled "Leftovers: None".
- T009 (RUN-2026-11-30-T009-PLAN): `save-warning` and `save-status` are added to the design standard's testid vocabulary — add, don't rename.

## T007 QA (RUN-2026-11-30-T007-QA)

- T007 (RUN-2026-11-30-T007-QA): A cooked recipe with enough servings always claims its free target slot as a leftover, and the search does not try a normal cook there. This is the specified behaviour (PRD F05, plan design "claim the target"), and a leftover costs no new keys, so it never worsens the objective. Not a defect.
- T007 (RUN-2026-11-30-T007-QA): The serving note is computed at view time from the cached library, as the plan decided. A recipe removed from the cache shows no note; recorded as a non-blocking limitation.
- T007 (RUN-2026-11-30-T007-QA): Leftover rows keep the source recipe id with `save_status=PENDING` and are told apart by `kind="leftover"`. No save service exists yet, so the save task (T009) must write them as "Leftovers: <name>" note entries and keep them out of the shopping list and out of the variety history. Leftover slots omit `data-recipe-id` as the plan specifies; the design standard lists the attribute for slots in general and the plan narrows it to cooked slots.

## T009 QA (RUN-2026-11-30-T009-QA)

- T009 (RUN-2026-11-30-T009-QA): Re-saving a `saved` or `partial` plan re-writes every writable slot, including slots already saved, so a retry after a partial failure duplicates Mealie entries. The plan and criterion 7 specify this (a second save warns and makes a second list), and the PRD is silent, so it is a spec question and not a defect. A candidate follow-up is to retry only failed slots; this needs a product decision.
- T009 (RUN-2026-11-30-T009-QA): `save-status` and `save-warning` still need adding to the design standard's `data-testid` vocabulary. The file is protected from the Build agent, so a human or the follow-up task must add them. Non-blocking because no test reads the standard.
- T009 (RUN-2026-11-30-T009-QA): The add-recipe-to-list path `.../lists/{id}/recipe/{recipe_id}` remains unverified against the pinned Mealie. Run the contract tests with `MEALIE_TEST_URL` and reconcile ADR-005 and the client together.

## T008 Plan (RUN-2026-11-30-T008-PLAN)

- T008 (RUN-2026-11-30-T008-PLAN): Options and swap use the cached library; regenerate refreshes it like create — swaps stay fast and offline-tolerant, regeneration sees current recipes.
- T008 (RUN-2026-11-30-T008-PLAN): The swap rule is symmetric (later cooks within N days also block) and reuses `is_allowed` — one rule `x - c >= N` for history, in-plan and swaps.
- T008 (RUN-2026-11-30-T008-PLAN): The slot's current recipe is excluded from options and posting it is a 422 — the task says swap to "another" recipe.
- T008 (RUN-2026-11-30-T008-PLAN): Any slot kind can be swapped or cleared; swapping a leftover slot makes it a normal cooked slot — the user may want a different meal there.
- T008 (RUN-2026-11-30-T008-PLAN): Only the edited slot may claim a leftover target, and only when it is `empty` — implements ADR-006's forward pass without undoing a user's clear.
- T008 (RUN-2026-11-30-T008-PLAN): Edits keep plan `status` and reset changed slots to `pending` with the error cleared; regenerate resets every slot — T009's persisted status drives the already-saved warning and a changed slot has no valid save result.
- T008 (RUN-2026-11-30-T008-PLAN): Disallowed swap is 422 with `That recipe can't be used in this slot`; Mealie failures are 200 with the message; non-HTMX POSTs return 200 full page — matches T003/T004/T009 conventions.
- T008 (RUN-2026-11-30-T008-PLAN): Regenerate takes an optional hidden `seed` for deterministic tests, otherwise a new seed always differs from the old — keeps "regenerating changes the seed" true.
- T008 (RUN-2026-11-30-T008-PLAN): `swap`, `clear` and `options` live in a new `PlanEditService`; `regenerate` stays in `PlanService` — it shares generation code with `create`.
- T008 (RUN-2026-11-30-T008-PLAN): New testids `swap-<date>-<meal>`, `clear-<date>-<meal>`, `slot-options`, `option-<recipe_id>`, `regenerate`, `edit-status` — the design standard is protected, so a human adds them to its vocabulary.

## T008 QA (RUN-2026-11-30-T008-QA)

- T008 (RUN-2026-11-30-T008-QA): A rejected swap returning 422 is not a defect. `base.html`'s htmx config swaps 422 responses, so `edit-status` shows, and the design standard says validation failures are 422 re-renders.
- T008 (RUN-2026-11-30-T008-QA): An invalid `seed` on regenerate is silently ignored, as criterion 5 and `PlanForm._parse_seed` specify. It is a test hook, so no message is needed. Not a defect.
- T008 (RUN-2026-11-30-T008-QA): Editing or regenerating a `saved` or `partial` plan keeps its status and resets changed slots to `pending`, as criterion 6 specifies. A re-save then writes a second Mealie entry for each saved slot. This is the T009 re-save spec question and needs a product decision (for example update or skip already-saved slots). Not a defect.
- T008 (RUN-2026-11-30-T008-QA): Options and swap read Mealie history, so a Mealie outage gives a 200 with its `user_message` and no change (criterion 8). Clear needs no history and works offline. The plan's "offline-tolerant" means no saved connection plus a cached library, not a Mealie outage.
- T008 (RUN-2026-11-30-T008-QA): The six T008 testids still need adding to the design standard's vocabulary. The file is protected from Build, so a human or a follow-up task must add them. Non-blocking.

## T010 Plan (RUN-2026-11-30-T010-PLAN)

- T010 (RUN-2026-11-30-T010-PLAN): Mealie image pinned to `v2.8.0` in compose and CI — no tag was chosen at Skeleton; this matches the fake's version.
- T010 (RUN-2026-11-30-T010-PLAN): Browser tests use the in-process `FakeMealie` transport via the existing `Overrides` seam — ADR-003 allows no network in browser tests.
- T010 (RUN-2026-11-30-T010-PLAN): `live_server` is function-scoped and reuses the `app` fixture — one database per test keeps tests order independent.
- T010 (RUN-2026-11-30-T010-PLAN): The browser flow edits a slot with Clear, not Swap — clear is deterministic for any unseeded plan.
- T010 (RUN-2026-11-30-T010-PLAN): Static packaging checks are text checks, and the real `docker build` and `/healthz` run in a separate CI `docker` job — ADR-001 keeps Docker out of `factory/validate`, and no PyYAML dependency is added.
- T010 (RUN-2026-11-30-T010-PLAN): Healthcheck uses Python `urllib` — the slim image has no curl.
- T010 (RUN-2026-11-30-T010-PLAN): A unit test asserts every M1 acceptance entry is enabled and unskipped — the task criterion then fails loudly if a marker returns.
- T010 (RUN-2026-11-30-T010-PLAN): Any client or fake mismatch exposed by the first real-Mealie CI contract run (notably the add-recipe-to-list path) is fixed in this task with the ADR text — T009 QA left that check to this run.

## T010 QA (RUN-2026-11-30-T010-QA)

- T010 (RUN-2026-11-30-T010-QA): Plan criteria 1 (CI `docker` job), 6 (compose/CI tag-equality test) and 7 (CI Mealie service, `MEALIE_TEST_REQUIRED=1`) are not delivered because Build is blocked from `.github/`. Judged a spec/environment gap, not a Build defect: Build cannot fix it, so it is non-blocking and needs a human or factory follow-up. Until it lands, the Docker build, Mealie tag `v2.8.0` and the T009 save path against real Mealie remain unproven, and the plan decision that CI contract failures are fixed in this task moves to that follow-up.
- T010 (RUN-2026-11-30-T010-QA): Correctness-pass nits (unpinned uv image, bind-mount ownership, `networkidle`, `live_server` error visibility) are Low and non-blocking. Rejected as defects: `depends_on` without a healthcheck and the browser collection hook.

## T026 Plan (RUN-2026-12-01-T026-PLAN)

- T026 (RUN-2026-12-01-T026-PLAN): Plan link is current on `/` and `/plans/...`, Settings on `/settings` and `/settings/...` — the task fixes only `/` and `/settings*`; the plan page belongs to Plan.
- T026 (RUN-2026-12-01-T026-PLAN): `render()` passes `request` to every template and `base.html` derives the current page from `request.url.path` — one place covers every sub-page and re-render; an `is defined` guard keeps contextless renders working.
- T026 (RUN-2026-12-01-T026-PLAN): Bare `<button>` elements are styled as primary as well as `.btn` — existing forms carry no classes until T028 to T030.
- T026 (RUN-2026-12-01-T026-PLAN): `.warning` and plain info messages use `--surface-sunk`, not saffron — saffron only marks shared ingredients.
- T026 (RUN-2026-12-01-T026-PLAN): Literal structural sizes (nav 56px, 44px touch targets, 560px and 1120px widths, 640px breakpoint, 1px and 2px lines) are allowed in `app.css`; colours, radii and spacing come from tokens — the tokens define no size variables and design.md gives these numbers.
- T026 (RUN-2026-12-01-T026-PLAN): Headings use Bricolage weights 600 and 700 only — only those are vendored.
- T026 (RUN-2026-12-01-T026-PLAN): The login and setup card is max 400px wide — no auth mockup exists.
- T026 (RUN-2026-12-01-T026-PLAN): Font digests are learned from a first `factory-fetch` run and then pinned with `--sha256` — the PRD gives URLs, not hashes.
- T026 (RUN-2026-12-01-T026-PLAN): The Pico integration test in `test_web_shell.py` is replaced, not kept — ADR-009 supersedes the Pico choice.

## T026 QA (RUN-2026-12-01-T026-QA-REV2)

- T026 (RUN-2026-12-01-T026-QA-REV2): The plan decision on literal structural sizes stands; AGENTS.md's "sizes ... from tokens" is read as colours, spacing and radii, since tokens.css defines no size variables.
- T026 (RUN-2026-12-01-T026-QA-REV2): The neutral `.warning` styling stands — saffron is reserved for shared ingredients (design.md, design standard).

## T025 Plan (RUN-2026-11-30-T025-PLAN)

- T025 (RUN-2026-11-30-T025-PLAN): The flag is stored as `plans.exhaustive` (default true) via Alembic revision 0002 — the search is time-budgeted, so a reload cannot recompute it.
- T025 (RUN-2026-11-30-T025-PLAN): Plans that exist before the migration read as exhaustive — no record of how they finished, and a false warning is worse than none.
- T025 (RUN-2026-11-30-T025-PLAN): Swap and clear keep the stored flag and regenerate resets it — the flag describes how the generator finished, not later edits.
- T025 (RUN-2026-11-30-T025-PLAN): Tests lower the budget by monkeypatching the module constant `services.planning.MAX_NODES`, which `_generate` passes on each call — no new `PlanService` constructor argument.
- T025 (RUN-2026-11-30-T025-PLAN): `plan_meals` keeps `Collection[str]` for staples and normalises inside with `staple_set` — callers keep working and `staple_set` is idempotent.
- T025 (RUN-2026-11-30-T025-PLAN): `plan-approximate` is a `role="status"` element inside `#plan-grid`, so full-page and HTMX renders match; the testid still needs adding to the protected design standard.
- T025 (RUN-2026-11-30-T025-PLAN): The new empties-versus-distinct unit test uses same-meal leftovers — a leftover lowers empties without adding ingredients, the case T007 left untested.

## T024 Plan (RUN-2026-11-30-T024-PLAN)

- T024 (RUN-2026-11-30-T024-PLAN): Written entries are tracked by Mealie id in `plan_slots.mealie_entry_id` — deleting an edited slot's old entry needs the id.
- T024 (RUN-2026-11-30-T024-PLAN): Entries awaiting deletion live in `plans.stale_entry_ids` (`{id, date, meal}` items) — regenerate recreates all slot rows and a cleared slot is not writable, so only a plan-level list survives both. Migration `0003`.
- T024 (RUN-2026-11-30-T024-PLAN): Mealie v2 allows deleting a meal-plan entry (`DELETE /api/households/mealplans/{id}`), so edited slots replace the old entry; "left in place" is reported only when the delete fails. The contract test confirms it on v2.8.0.
- T024 (RUN-2026-11-30-T024-PLAN): The old entry is deleted before the new one is written, and the new write is skipped if the delete fails — Mealie never shows two entries for one slot.
- T024 (RUN-2026-11-30-T024-PLAN): A 404 on delete counts as success — the entry being gone is the goal.
- T024 (RUN-2026-11-30-T024-PLAN): The shopping list's Mealie id is stored on the plan and the list is created once; re-saves add only recipes not already on it — replaces T009's "second save makes a second list" and avoids Mealie's quantity increment doubling items.
- T024 (RUN-2026-11-30-T024-PLAN): "Writes exactly the failed slots" counts meal-plan entry writes; the retried recipe's list add is the one extra write and the test asserts that exact set.
- T024 (RUN-2026-11-30-T024-PLAN): A re-save with nothing to write answers "Nothing new to save — every entry is already in Mealie", writes nothing and leaves the plan status alone.
- T024 (RUN-2026-11-30-T024-PLAN): The double-submit guard is a server-side `SaveGuard` on `app.state` plus `hx-disabled-elt`/`hx-sync` — no inline scripts are allowed and a plain form post has no client hook.
- T024 (RUN-2026-11-30-T024-PLAN): `_writable` stays the single row filter and the leftover name check moves beside it as `_problem` — leftovers already carry a recipe id, and silently skipping nameless ones would hide a failure.
- T024 (RUN-2026-11-30-T024-PLAN): `ALREADY_SAVED_WARNING` is reworded (not PRD text) because it claimed saving again adds a shopping list.
- T024 (RUN-2026-11-30-T024-PLAN): `save-status` and `save-warning` still need adding to the protected design standard's `data-testid` vocabulary. Human follow-up.

## T025 QA (RUN-2026-11-30-T025-QA)

- T025 (RUN-2026-11-30-T025-QA): Correctness nit "the approximate banner stays after the user hand-edits the plan" contradicts no acceptance criterion; it follows the plan decision that swap and clear keep the stored flag. Spec question, non-blocking. Clearing the banner on edit would be a new decision and task.
- T025 (RUN-2026-11-30-T025-QA): `plan-approximate` still needs adding to the protected design standard's `data-testid` vocabulary. Human follow-up, non-blocking because no test reads the standard.

## T024 QA (RUN-2026-11-30-T024-QA)

- T024 (RUN-2026-11-30-T024-QA): Correctness finding "the shopping list is never reconciled after slots change" (recipes of removed slots stay on the list) contradicts no acceptance criterion; the plan's Risks accept an additive list. Spec question, non-blocking. Reconciling needs a new decision and task.
- T024 (RUN-2026-11-30-T024-QA): Criterion 5 writes the stale-delete text as `({error})`; the plan's Design table and the build use ` — {error}`, and tests assert the shared substring. Spec question, non-blocking; the plan's table wording stands.
- T024 (RUN-2026-11-30-T024-QA): A shopping-list add failure on a re-save is not retried, because only freshly written recipes are offered once the list id is stored. Criterion 6 limits re-save adds to newly saved slots, so this is a gap beyond it and not a break. Non-blocking, in the follow-up task.

## T024 QA round 2 (RUN-2026-11-30-T024-QA-REV2)

- T024 (RUN-2026-11-30-T024-QA-REV2): The "nothing new" re-save leaves a `partial` plan `partial` after an earlier list-add failure, and its text says every entry is already in Mealie. The text is true of entries, and the plan decides that a nothing-to-write re-save leaves status alone. Spec question, non-blocking; it shares the fix with the list-add retry in the follow-up task.
- T024 (RUN-2026-11-30-T024-QA-REV2): The guard serialises saves of one plan only; swap, clear and regenerate during a save are not blocked. Criterion 8 requires only overlapping saves to write once. Non-blocking; each slot commits separately, and a concurrent edit just leaves that slot pending for the next save.
- T024 (RUN-2026-11-30-T024-QA-REV2): Mealie v2.8.0 returns an integer meal-plan entry id; the client now stores it as a `str`, which the design standard's "ids stored as strings" rule matches. No change to the plan.

## T016 Plan (RUN-2026-11-30-T016-PLAN)

- T016 (RUN-2026-11-30-T016-PLAN): `place` returns the target as a slot key `(date, meal)`, not a database id — the domain stays free of persistence ids and T017 maps the key to `target_slot_id`.
- T016 (RUN-2026-11-30-T016-PLAN): `place` takes `SlotState` slots, a recipe-id-to-keys map and a `cooks` date collection, and reuses public `variety.swap_allowed` — no variety logic is copied and nothing private is exposed.
- T016 (RUN-2026-11-30-T016-PLAN): Distinct counts use `RECIPE` slots only — leftover slots repeat their source's keys, so they never change the union.
- T016 (RUN-2026-11-30-T016-PLAN): `suggestions.target_slot_id` is `ON DELETE SET NULL` — regenerate and edits recreate slot rows, and a suggestion must survive that without an IntegrityError.
- T016 (RUN-2026-11-30-T016-PLAN): `UtcDateTime` named in the task does not exist, so `denied_at` uses `DateTime(timezone=True)` like `Plan.created_at` — a new type is not worth it for one column.
- T016 (RUN-2026-11-30-T016-PLAN): No unique constraint on `(plan_id, url)` — ADR-004 gives none and the duplicate drop is a T017 pipeline check.
- T016 (RUN-2026-11-30-T016-PLAN): `set_status` takes an optional `mealie_recipe_id` and denied-URL `add` is idempotent — T018 records the import in one update and denying twice must not fail.
- T016 (RUN-2026-11-30-T016-PLAN): Swapping a slot that is a leftover source is allowed by `place` (the spec ranks by count only); T018's leftover recompute empties the orphaned leftover slot.

## T015 Plan (RUN-2026-11-30-T015-PLAN)

- T015 (RUN-2026-11-30-T015-PLAN): `test_scrape` returns a new domain type `ScrapePreview(name, ingredients: tuple[IngredientLine, ...], servings, url)` — reusing `IngredientLine` lets T017 derive keys with the existing `domain/ingredients.py`.
- T015 (RUN-2026-11-30-T015-PLAN): A page with no name or no usable ingredient raises the existing `MealieApiError(200, "...")` and no new error class is added — the task says to reuse the existing messages, and the user-facing text stays "Mealie returned an error (200)"; callers only drop the URL.
- T015 (RUN-2026-11-30-T015-PLAN): `test_scrape` echoes the URL the caller passed, not one from Mealie's reply — the dedupe and allow/deny checks compare the app's own normalised URL.
- T015 (RUN-2026-11-30-T015-PLAN): `create_from_url` returns the slug string from Mealie's JSON-string reply and a non-string or empty reply is `MealieApiError(200, ...)` — the task says the caller then fetches with `get_recipe`.
- T015 (RUN-2026-11-30-T015-PLAN): Both calls POST once with a 30 s timeout set per request, never retried — ADR-005 retries idempotent GETs only, and `create-url` writes.
- T015 (RUN-2026-11-30-T015-PLAN): `FakeMealie.create-url` answers 409 when a recipe with the same `org_url` exists and 400 for an unknown page — mirrors Mealie's duplicate and scrape-failure answers; the contract test confirms the real status and the fake is fixed if it differs.
- T015 (RUN-2026-11-30-T015-PLAN): The contract fixture page server is built here (stdlib `http.server` in a session fixture, bound to the port of `MEALIE_TEST_FIXTURE_BASE_URL`) — ADR-003 specifies it, no `tests/contract/pages/` exists yet and these are its first users.

## T015 QA round 2 (RUN-2026-11-30-T015-QA-2)

- T015 (RUN-2026-11-30-T015-QA-2): Skipping the scrape contract tests when `MEALIE_TEST_FIXTURE_BASE_URL` is unset, even under `MEALIE_TEST_REQUIRED=1`, does not breach the testing standard, which gates only on `MEALIE_TEST_URL`. It weakens the intent of required mode, so it is non-blocking. Restore the fail in required mode once CI sets the fixture URL.
- T015 (RUN-2026-11-30-T015-QA-2): The human-supplied CI log shows real Mealie v2.8.0 refuses scrape and import of private or local addresses (500, `InvalidDomainError`). The happy-path fixture contract tests assert false behaviour, and `FakeMealie` accepts local pages. This is blocking under the testing standard's "fix the fake in the same change", and the plan's fallback applies (assert the error path).

## T015 QA round 3 (RUN-2026-11-30-T015-QA-3)

- T015 (RUN-2026-11-30-T015-QA-3): Build-3 resolves the round 2 blocking issue. Contract tests assert `MealieApiError` 500 and no recipe created for local addresses, and `FakeMealie.mark_local` agrees. Verdict Pass With Minor Issues. The real-Mealie success shapes (servings, slug, 400, 409) stay unverified and belong to T022.
- T015 (RUN-2026-11-30-T015-QA-3): A blank name or no ingredients raising `MealieApiError(200, ...)` with the generic user message is the planned behaviour (plan criteria 2 and 7). The PRD has no exact wording for it, so it is not a defect. Any specific wording is for T017 and T018.

## T014 plan (RUN-2026-11-30-T014-PLAN)

- T014 (RUN-2026-11-30-T014-PLAN): `normalise_url` keeps `www.` and any port; only domain entries strip `www.` — ADR-007 lists only lower-casing the host, and stripping would change which URLs compare equal.
- T014 (RUN-2026-11-30-T014-PLAN): An empty path after trimming gives no trailing slash (`https://example.com`) — literal reading of "drop a trailing `/`", and `x.com` and `x.com/` become equal.
- T014 (RUN-2026-11-30-T014-PLAN): Query filtering works on raw `&` segments, not parse and re-encode — remaining params stay byte-identical and ordered.
- T014 (RUN-2026-11-30-T014-PLAN): `normalise_domain` requires a dot and `[a-z0-9-]` labels, and rejects ports, paths and userinfo — the task says reject URL-shaped input, and single-label names are never recipe sites.
- T014 (RUN-2026-11-30-T014-PLAN): Add a pure `url_host` helper to `domains.py` — T017 and T019 both need a host from a normalised URL.
- T014 (RUN-2026-11-30-T014-PLAN): New messages `INVALID_DOMAIN`, `INVALID_SITE_RULE`, `SITE_SAVED` and an `error-rule` testid — the PRD gives no wording and a tampered rule needs a visible error.
- T014 (RUN-2026-11-30-T014-PLAN): Site routes live in `routes/settings.py`, already guarded — matches the design standard's route table.
- T014 (RUN-2026-11-30-T014-PLAN): Removing an unknown or unnormalisable domain is a quiet 200 — deletion is idempotent.
- T014 (RUN-2026-11-30-T014-PLAN): `rule_for` filters all rows in Python with `domain_matches` — one matching definition; lists are tiny.
- T014 (RUN-2026-11-30-T014-PLAN): The F08 "moves between lists" marker is removed only locally to verify, then restored — the task forbids removing markers.

## T023 Plan (RUN-2026-11-30-T023-PLAN)

- T023 (RUN-2026-11-30-T023-PLAN): Messages move to top-level `mealie_manager/messages.py` and `web/messages.py` is deleted — every layer may import a module with no imports of its own, and a re-export would leave two definition paths.
- T023 (RUN-2026-11-30-T023-PLAN): The unused `SAVE_STALE_LEFT` re-export is dropped — it was the only reason the messages module imported from `services/`.
- T023 (RUN-2026-11-30-T023-PLAN): Redirect text is `Mealie redirected the request ({status}) — check the URL, including http or https`, on a new `MealieRedirectError` — the likely cause is an http-to-https upgrade, and the `Location` header is never shown.
- T023 (RUN-2026-11-30-T023-PLAN): One definition per Mealie error message means each exception builds its text once and `user_message` returns `str(self)` — removes the duplicated f-strings without moving texts out of the client.
- T023 (RUN-2026-11-30-T023-PLAN): `httpx.InvalidURL` and `httpx.RequestError` are mapped in the settings service, not in the client constructor — the task puts the fix in the settings check.
- T023 (RUN-2026-11-30-T023-PLAN): Skipped recipes are reported through `LibraryService.problems` plus a warning log and `refresh()` keeps its return type — `PlanService` callers need no change.
- T023 (RUN-2026-11-30-T023-PLAN): Only `MealieApiError` from a detail fetch is skipped; auth and unreachable errors still fail the refresh — otherwise a wrong key would look like a clean partial refresh.
- T023 (RUN-2026-11-30-T023-PLAN): Malformed list entries are skipped inside `list_recipes` and counted in `RecipePage.skipped` — raw JSON must not leave the client; this changes three rows of an existing unit test that asserted a bad entry fails the page.
- T023 (RUN-2026-11-30-T023-PLAN): A skipped recipe keeps its stale cached row — `delete_missing` uses the full Mealie id set so a transient error does not erase a known recipe.
- T023 (RUN-2026-11-30-T023-PLAN): Integer parsing accepts ASCII digits only after trimming surrounding whitespace (rejects `+5`, `-5`, `٣`, `５`, `1_000`) — `int()` accepts all of them; the helper `parse_ascii_int` lives in `web/forms.py`.
- T023 (RUN-2026-11-30-T023-PLAN): `PlanService.client` keeps type `MealieClient | None` and loses only its default — the task says required, and not-connected callers pass None explicitly.
- T023 (RUN-2026-11-30-T023-PLAN): The import-direction test uses `ast` and adds no dependency — no ADR allows an import-linter package.

## T023 QA (RUN-2026-11-30-QA)

- T023 (RUN-2026-11-30-T023-QA): A malformed list entry is dropped by the client, so its id is missing from `summaries` and `delete_missing` purges that recipe's cached row. This sits against the plan decision that a skipped recipe keeps its stale row, but that decision names the detail-fetch failure and an entry with no readable id cannot be matched to a cache row. Spec question, non-blocking; the follow-up can keep rows whose id is readable.
- T023 (RUN-2026-11-30-T023-QA): `LibraryService.problems` has no UI reader. The plan reports skipped recipes through `problems` and a warning log only, so this is not a defect. Showing it needs a decision in T017 or later.
- T023 (RUN-2026-11-30-T023-QA): The unreachable message echoes the submitted URL as it did before this task, and the PRD text is `Could not reach Mealie at <url>`. Userinfo in the URL is the admin's own input, so this is Low and non-blocking.
- T023 (RUN-2026-11-30-T023-QA): `src/mealie_manager/web/messages.py` remains as a docstring stub because Build could not delete it; nothing imports it. A human deletes it with `git rm`.

## T011 Plan (RUN-2026-11-30-T011-PLAN)

- T011 (RUN-2026-11-30-T011-PLAN): Both 401 and 403 map to `LlmAuthError` — Anthropic uses 403 for a key without permission, and the user's remedy is the same.
- T011 (RUN-2026-11-30-T011-PLAN): `LlmUnavailableError` covers 5xx, 429, other statuses, timeouts and connection failures, with the status in the text when known — the PRD names only the auth message.
- T011 (RUN-2026-11-30-T011-PLAN): The SDK client uses `max_retries=0` — ADR-007 specifies no LLM retry, and the SDK's default retries would slow and de-randomise failure tests.
- T011 (RUN-2026-11-30-T011-PLAN): Excluded domains go in the prompt and as the tool's `blocked_domains` — the prompt alone is advisory; T017 still re-checks every URL.
- T011 (RUN-2026-11-30-T011-PLAN): When a JSON object with a `urls` list parses, its list (even empty) is the answer and the regex is not tried — prose URLs beside an intentional empty answer must not leak back in.
- T011 (RUN-2026-11-30-T011-PLAN): The adapter does not truncate results to `count` — extras cost nothing and T017's drops may need them.
- T011 (RUN-2026-11-30-T011-PLAN): Only `text` content blocks are read; search-result blocks and their URLs are ignored — they are hits, not the model's chosen pages, and feature 9 says discard everything else.
- T011 (RUN-2026-11-30-T011-PLAN): `build_prompt` and `parse_recipe_urls` are public in `base.py` — T012's adapters share them.
- T011 (RUN-2026-11-30-T011-PLAN): The registry lists only `anthropic` now while default-model constants cover all three — an entry without an adapter would break the registry type; T012 adds the rest.
- T011 (RUN-2026-11-30-T011-PLAN): `create_finder` treats a blank or `None` model as the provider default, and an unknown provider raises a typed `UnknownProviderError(LlmError)`.
- T011 (RUN-2026-11-30-T011-PLAN): The adapter has a custom `repr` and keeps the key out of every message — the coding standard forbids rendering keys.
- T011 (RUN-2026-11-30-T011-PLAN): Tool type `web_search_20250305` is used rather than the newer dated variants — widest support; T020 can bump it.

## T011 QA (RUN-2026-11-30-T011-QA)

- T011 (RUN-2026-11-30-T011-QA): Ignoring `stop_reason` (`pause_turn`, `max_tokens`), so a paused turn gives fewer URLs or `[]` without an error, is the planned behaviour: the plan's Risks defer continuation to T020, and criterion 2 requires `[]` for a reply with no URL. Spec question, non-blocking. `max_tokens` counts output only, so 2048 is ample for the JSON answer.
- T011 (RUN-2026-11-30-T011-QA): Default model `claude-sonnet-4-5` is fixed by criterion 9 but reaches end of life on 2026-11-30 according to the SDK warning. Spec question, non-blocking for T011. `DEFAULT_ANTHROPIC_MODEL` must be updated to a current model before any task makes live calls with the default: in T013 or T017 if T020 has not run first.
- T012 (RUN-2026-11-30-T012-PLAN): OpenAI is tested with an `httpx2` mock transport, not `respx` — the installed OpenAI SDK is built on `httpx2`, which `respx` cannot intercept.
- T012 (RUN-2026-11-30-T012-PLAN): Gemini is tested through the SDK's `HttpOptions.httpx_client` with an `httpx` mock transport — the SDK supports injection, so no monkeypatch is needed and the intercept stays in test code.
- T012 (RUN-2026-11-30-T012-PLAN): Both adapters take an optional keyword-only `http_client` — keeps the registry's `(api_key, model)` factory signature and gives tests a seam.
- T012 (RUN-2026-11-30-T012-PLAN): Excluded domains go in the prompt only for OpenAI and Gemini — OpenAI's `web_search` has only `allowed_domains` and Gemini API does not support `exclude_domains`; T017's deny check is the guarantee.
- T012 (RUN-2026-11-30-T012-PLAN): Gemini 400 with `API_KEY_INVALID` maps to `LlmAuthError` — it is how Gemini rejects a bad key, and the PRD message must show.
- T012 (RUN-2026-11-30-T012-PLAN): Gemini `check_key` takes only the first item of the model-list pager — keeps it to one request.
- T012 (RUN-2026-11-30-T012-PLAN): No smoke test added — `tests/smoke/` does not exist and live smoke belongs to T020; default models unchanged.
- T011 (RUN-2026-11-30-T011-QA): Testing the Anthropic adapter with an `httpx2.MockTransport` that raises on any unmocked request, not `respx`, meets the intent of criterion 11 and the testing standard ("LLM adapters with `respx`"). The SDK's transport is `httpx2`, which `respx` cannot intercept. T012 checks its SDKs' transports first and uses the same pattern where needed.
- T011 (RUN-2026-11-30-T011-QA): `blocked_domains` and the prompt's excluded domains are not normalised in the adapter. The caller (T017) must pass stored, `normalise_domain`-normalised entries, because a URL-shaped entry makes Anthropic answer 400, which is shown as unavailable.
- T011 (RUN-2026-11-30-T011-QA): The fallback regex stops at parentheses, as the plan's design specifies, so URLs such as `.../chicken_(roast)` are truncated on the regex path only. Spec question, non-blocking; balanced-parenthesis support goes in the follow-up.
- T011 (RUN-2026-11-30-T011-QA): Text blocks are joined with `""` on purpose. Citation-split JSON must reassemble, and the brace scan still finds a JSON answer glued to prose. The correctness-pass suggestion to join with a separator is rejected.

## T012 QA (RUN-2026-11-30-T012-QA)

- T012 (RUN-2026-11-30-T012-QA): An empty, blocked or safety-filtered reply (Gemini `response.text` None, OpenAI non-completed status) giving `[]` and no error follows criterion 3 ("a reply with no URL gives `[]` without an error") and the plan's design (`response.text or ""`). Spec question, non-blocking; surfacing a provider error for blocked or incomplete replies needs a new decision, with T020's live run.

## T032 Plan (RUN-2026-12-01-T032-PLAN)

- T032 (RUN-2026-12-01-T032-PLAN): `pick_model` lives in `clients/llm/base.py` and matches names exactly — it is pure, sits beside the port, and the task says "first preferred entry that appears in available".
- T032 (RUN-2026-12-01-T032-PLAN): Adapters strip Gemini's `models/` prefix in `list_models()` — so `PREFERRED_MODELS` holds bare names for every provider.
- T032 (RUN-2026-12-01-T032-PLAN): `PREFERRED_MODELS` real names are best guesses (lightest first), unverified until T039's smoke test — the task says so; tests use the `("m1", "m2")` override.
- T032 (RUN-2026-12-01-T032-PLAN): Save checks the key by listing models, so a rejected key or an unreachable provider now stores nothing — Save needs the list to pick a model, and storing nothing matches the "none available" rule.
- T032 (RUN-2026-12-01-T032-PLAN): Linking a second provider returns 422 with `error-provider` "Remove <Provider> before linking another provider" — the PRD gives no wording; this reuses the old `error-provider` slot and tells the user what to do.
- T032 (RUN-2026-12-01-T032-PLAN): Re-saving the already linked provider is allowed (new key, model picked again) — the one-provider rule forbids a second provider, not a key change.
- T032 (RUN-2026-12-01-T032-PLAN): While a provider is linked, the settings page renders only that provider's section; with none, the three sections stay — meets "the UI never offers link" without the picker, which is T034.
- T032 (RUN-2026-12-01-T032-PLAN): `provider-model` is omitted when `chosen_model` is NULL, with a plain hint instead — the test id means "the chosen model", so it must not hold other text.
- T032 (RUN-2026-12-01-T032-PLAN): The two new classification tables and `recipe_cache.tags` / `plans.classification_failed` get ORM models but no repositories or reads — their consumers are T033; the migration must match the models for the no-diff check.
- T032 (RUN-2026-12-01-T032-PLAN): On upgrade with no active provider and several rows, all rows are deleted — ADR-011 keeps only the old active row or a lone row.
- T032 (RUN-2026-12-01-T032-PLAN): First-use pick lives in `ProviderService.finder()`, which may raise `LlmError`; `SuggestionService.discover` catches it and returns the message as the status — keeps planning working and reuses the provider-error notice path.
- T012 (RUN-2026-11-30-T012-QA): `httpx2` is imported directly by three adapters but not declared in `pyproject.toml`. The plan defers `uv add httpx2` to the T011 follow-up, and the locked install resolves it. Non-blocking; declare it in the follow-up.
- T012 (RUN-2026-11-30-T012-QA): Setting `options.httpx_client` after construction instead of passing it to `HttpOptions(...)` is a small deviation from the plan's wording; tests prove the injected client is used. Non-blocking.

## T020 plan (RUN-2026-11-30-T020-PLAN)

- T020 (RUN-2026-11-30-T020-PLAN): Default model constants are left unchanged — the factory has no keys, so no replacement can be confirmed; notes record "not yet confirmed" and flag `claude-sonnet-4-5` as past end of life.
- T020 (RUN-2026-11-30-T020-PLAN): Runtime `pytest.skip()` in a helper rather than `skipif` — the ban in the testing standard covers pending acceptance tests only, and the reason can name the variable.
- T020 (RUN-2026-11-30-T020-PLAN): Three explicit tests, not one parametrised test — the task says one test per provider, and `-k <provider>` controls cost.
- T020 (RUN-2026-11-30-T020-PLAN): Smoke assertions do not require a non-empty result — the task says to assert only list-of-http(s)-URLs and the count cap.
- T020 (RUN-2026-11-30-T020-PLAN): Added `tests/unit/test_smoke_layout.py` (AST import allow-list and marker check) — those criteria cannot be shown by a keyless run.
- T020 (RUN-2026-11-30-T020-PLAN): No `pyproject.toml` change — the `smoke` marker and `-m 'not smoke'` already exist; Build only verifies that a later `-m smoke` overrides it.

## T013 plan (RUN-2026-11-30-T013-PLAN)

- T013 (RUN-2026-11-30-T013-PLAN): One `ai_providers.html` section with one `provider_section.html` per provider, all swapping `#ai-providers` — each provider saves alone, and the active label must update across all.
- T013 (RUN-2026-11-30-T013-PLAN): Save does not call `check_key`; Test is a separate action — a provider outage must not block storing a key, and testing writes nothing.
- T013 (RUN-2026-11-30-T013-PLAN): A blank key on Save keeps the stored key and updates only the model — key inputs render empty, so editing the model would otherwise force re-entering the key.
- T013 (RUN-2026-11-30-T013-PLAN): A blank model, or one equal to the provider default, is stored as NULL — it means "use the default", and the form shows the default in the field.
- T013 (RUN-2026-11-30-T013-PLAN): The service resolves the model before calling the finder factory, which takes a concrete `(provider, api_key, model)` — the fake records what a real adapter would use.
- T013 (RUN-2026-11-30-T013-PLAN): Saving a key does not make the provider active; "Make active" does, and activating an unlinked provider is a 422 — matches the task's separate set-active action.
- T013 (RUN-2026-11-30-T013-PLAN): A rejected or unavailable key answers 200 with the message in the status element; only a missing key is 422 — as for Mealie in T003.
- T013 (RUN-2026-11-30-T013-PLAN): Unknown provider names, including the `provider` field of `/active`, answer 404; `/active` is declared before `/{provider}` — the path variable would swallow it.
- T013 (RUN-2026-11-30-T013-PLAN): Deleting an unlinked provider is a quiet 200 — idempotent, as for site rules.
- T013 (RUN-2026-11-30-T013-PLAN): `FakeLlmAuthError` is removed and the fake raises the real `LlmAuthError` with the registry display name; `FakeUrlFinder` gains `key_checks` — "exactly one check_key call" needs a count.
- T013 (RUN-2026-11-30-T013-PLAN): `active_finder()` returns `None` for a missing row or unreadable key, never raising — T017 treats no finder as discovery off.
- T013 (RUN-2026-11-30-T013-PLAN): Default model constants stay unchanged, including the past-end-of-life Anthropic one — no key to confirm a replacement here, Test uses a models-list call, and T020 owns confirmation.

- T020 (RUN-2026-11-30-T020-QA): The smoke test passing on an empty URL list contradicts no defect bar; criterion 2 and the plan forbid asserting non-empty. Spec question, non-blocking. A retired model or changed tool shape returning [] stays green; tightening needs a human decision after the first live run. The substring-based layout checks are Low and non-blocking.

## T017 plan (RUN-2026-11-30-T017-PLAN)

- T017 (RUN-2026-11-30-T017-PLAN): The pipeline is `SuggestionService.discover(plan_id)` in `services/suggestion.py`, called by the routes after `PlanService.create` — keeps `PlanService`'s constructor unchanged and the committed library plan intact if discovery fails.
- T017 (RUN-2026-11-30-T017-PLAN): A discovery failure message is passed through a session flash on the 303 redirect rather than a new column — avoids a migration for a transient message.
- T017 (RUN-2026-11-30-T017-PLAN): The status text is the exception's own `user_message` — it already names the provider and carries the F02 wording "<Provider> rejected the API key".
- T017 (RUN-2026-11-30-T017-PLAN): A URL equal to a cached recipe's `org_url` (compared after normalising both) is dropped from suggestions — the planner already applied the variety rule to that library recipe.
- T017 (RUN-2026-11-30-T017-PLAN): `domain.place` gets a backward-compatible `locked` keyword so two suggestions never claim the same slot; claimed slots are replaced by a synthetic `web:<n>` recipe in the working states so later placements see the plan as it would be.
- T017 (RUN-2026-11-30-T017-PLAN): `data-placement` is `<date>-<meal>` or `none` (AT-010 test 4 requires the slot form), with `data-placement-kind="fill|swap|none"` added for the kind — the design standard text says `fill|swap|none` and needs updating.
- T017 (RUN-2026-11-30-T017-PLAN): A suggestion stores sorted ingredient keys and the URL host with `www.` kept — AT-010 expects `www.` hosts and keys feed the overlap rule.
- T017 (RUN-2026-11-30-T017-PLAN): `MealieApiError` from `test_scrape` drops the URL; any other `MealieError` stops discovery, keeps stored rows and returns its message — an auth or outage fault is not a bad URL.
- T017 (RUN-2026-11-30-T017-PLAN): Regenerate clears the plan's suggestions and re-runs discovery, and the suggestions section is inside `#plan-grid` — slot rows are recreated, so old targets would dangle and HTMX re-renders must show the queue.
- T017 (RUN-2026-11-30-T017-PLAN): `exclude_domains` is the stored deny-list entries, already `normalise_domain`-normalised — satisfies the T011 QA note that URL-shaped entries make Anthropic answer 400.
- T017 (RUN-2026-11-30-T017-PLAN): AT-009 and AT-010 are flipped to `enabled = true` in `acceptance.toml` along with the marker deletions — the manifest tracks what is on.
- T017 (RUN-2026-11-30-T017-PLAN): The asked count is not capped beyond `suggestion_count + empty_slots` — the PRD and task define it; scrape time is recorded as a risk.
- T017 (RUN-2026-11-30-T017-PLAN): The default Anthropic model (`claude-sonnet-4-5`, flagged past end of life in T011 QA) is not changed here — no key to confirm a replacement, and T020 owns confirmation.

## T029 Plan (RUN-2026-12-01-T029-PLAN)

- T029 (RUN-2026-12-01-T029-PLAN): Keep existing labels and headings ("People", "No leftovers", "Always deny", "Sites", "Denied URLs") instead of the mockup wording — no message changes are allowed, "Always deny" is PRD wording and tests locate controls by label.
- T029 (RUN-2026-12-01-T029-PLAN): Adopt the mockup h1 "Plan your meals" and intro as static copy outside `#plan-form` — fixed text, no behaviour, and the HTMX swap stays small.
- T029 (RUN-2026-12-01-T029-PLAN): Do not render the "10 slots · about 5 recipes to cook" hint — it needs planner figures, which are behaviour outside this restyle (ADR-010).
- T029 (RUN-2026-12-01-T029-PLAN): The "How plans are made" panel shows "14 days" as fixed copy — the task calls it fixed copy with no behaviour.
- T029 (RUN-2026-12-01-T029-PLAN): Option tiles are CSS-only (`:has(input:checked)`) with real inputs kept visible — no JS allowed beyond HTMX and hidden inputs would break keyboard and Playwright use.
- T029 (RUN-2026-12-01-T029-PLAN): Each settings section partial's root `<section id>` becomes the two-column grid — the HTMX swap target is that section, so the layout must be inside it.
- T029 (RUN-2026-12-01-T029-PLAN): The disabled "Active" provider button is styled as the Active pill and keeps its label — one control, same accessible name.
- T029 (RUN-2026-12-01-T029-PLAN): Status success and error styling uses a `data-status` attribute derived from existing state, never from message text — messages are exact PRD wording.
- T029 (RUN-2026-12-01-T029-PLAN): Control heights follow design.md (40px, 44px on phones), not the new-plan mockup's 44px — one rule for both pages.
- T029 (RUN-2026-12-01-T029-PLAN): Structural literals the tokens lack (section and panel padding, layout gap, pill type) are allowed in `app.css` — same rule as T026; colours, radii and the 4px scale use tokens.
- T027 (RUN-2026-12-01-T027-PLAN): `plan_insights` takes a `recipe_keys` mapping besides slots and staples — `SlotState` carries no ingredient keys, and this matches `place()` in `domain/suggestions.py`.
- T027 (RUN-2026-12-01-T027-PLAN): `suggestion_saving` takes suggestion keys, placement and target instead of a suggestion object — the domain has no suggestion model and must stay free of service types.
- T027 (RUN-2026-12-01-T027-PLAN): Promote `_union` to public `union_keys` in `domain/suggestions.py` and reuse it — one definition of distinct non-staple keys, as ADR-010 asks for reuse of the placement logic.
- T027 (RUN-2026-12-01-T027-PLAN): Compute insights in `PlanService.get` — every render path (create, reload, edit, regenerate, approve) already uses it.
- T027 (RUN-2026-12-01-T027-PLAN): `shared_counts` is a sorted tuple of pairs on the frozen result — keeps it immutable and deterministic.
- T027 (RUN-2026-12-01-T027-PLAN): The servings line shows `serves S` only when servings is truthy — 0 and None both mean unknown, as in `serving_note`.
- T027 (RUN-2026-12-01-T027-PLAN): Summary labels follow the design mockup while tests assert only the numbers — the task fixes test ids and number-only elements, not label wording.
- T027 (RUN-2026-12-01-T027-QA): Chip test ids keep the raw normalised key (`shared-soy sauce`) per ADR-010 and AT-016. The Intake Review's kebab-case slug is unresolved. Changing it means amending ADR-010 and AT-016 together, so it is left for the human and did not block T027.
- T028 (RUN-2026-12-01-T028-PLAN): Keep `plan-heading` and the row headers as ISO dates, styled in the data font — tests and the task fix the ISO text; the mockup title only suits "this week".
- T028 (RUN-2026-12-01-T028-PLAN): Add `SlotView.leftover_from` from the existing `leftover_of_slot_id` — the `from Tue dinner` line needs the source slot and no schema change is needed.
- T028 (RUN-2026-12-01-T028-PLAN): Leftovers tag is CSS `::before` with an empty alt; the literal `Leftovers: <name>` stays as a visually hidden prefix plus the name — keeps AT-005 text assertions passing.
- T028 (RUN-2026-12-01-T028-PLAN): Keep action labels `Swap`, `Choose`, `Clear`, without the mockup's `Find on the web` — that would be new behaviour.
- T028 (RUN-2026-12-01-T028-PLAN): Actions stay last in the DOM and CSS grid places them top-right (desktop) or sticky bottom (phone); Regenerate precedes Save — no duplicate buttons for the browser tests.
- T028 (RUN-2026-12-01-T028-PLAN): Move `save-warning`, `save-status`, `edit-status` above the summary, next to the buttons that cause them — test ids and text unchanged.
- T028 (RUN-2026-12-01-T028-PLAN): Summary callout reads `N web suggestion(s)` plus Review — the "share ingredients" figure belongs to T030.
- T028 (RUN-2026-12-01-T028-PLAN): Meal columns use `grid-auto-flow: column` on table rows, and phone meal labels come from `td::before` with `data-label` — no inline styles or extra markup.
- T028 (RUN-2026-12-01-T028-PLAN): Add only a 375px no-overflow browser test and a `leftover_from` integration test — the wider restyle browser checks belong to T031.

## T030 Plan (RUN-2026-12-01-T030-PLAN)

- T030 (RUN-2026-12-01-T030-PLAN): Show the saving only for pending cards — an approved or denied card is no longer a choice, and a figure against a plan that already includes it would mislead.
- T030 (RUN-2026-12-01-T030-PLAN): `suggestion-saving` is its own element beside `suggestion-servings` — the AT reads its text as the exact saving string, so it cannot also hold `serves S`.
- T030 (RUN-2026-12-01-T030-PLAN): `suggestion-servings` keeps its `Serves N` text — the task says to keep it exactly; the mockup's lowercase is only a style difference.
- T030 (RUN-2026-12-01-T030-PLAN): Compute the saving text and chip membership in `PlanService.get` — ADR-010 forbids template logic for figures and `get` already holds the slot states and recipe keys.
- T030 (RUN-2026-12-01-T030-PLAN): Chips mean "key already used by the current plan, non-staple"; every other name, staples included, is a plain pill — matches the mockup and saffron-for-shared-only.
- T030 (RUN-2026-12-01-T030-PLAN): Ingredient names render without commas and the one integration assertion `chicken, rice` becomes `chicken rice` — pills have no separators and F06 only checks that names are present.
- T030 (RUN-2026-12-01-T030-PLAN): Approve button reads "Approve and import" as in the mockup — the browser test matches by substring; fall back to "Approve" if an exact match is ever needed.
- T030 (RUN-2026-12-01-T030-PLAN): Add test id `suggestion-placement` for the "Would fill / Swap for / Shares ingredients" line — additive to the vocabulary, static copy over existing data.
- T030 (RUN-2026-12-01-T030-PLAN): Skip the mockup's page header, back link, "N waiting" line and footer — the task keeps the queue a section of the plan page and rules out a separate page.
- T030 (RUN-2026-12-01-T030-PLAN): `domain/insights.py` is unchanged — T027 delivered `suggestion_saving` and `format_saving`; this task only wires them in.
- T030 (RUN-2026-12-01-T030-PLAN): The "extra option" tag is styled neutral (`--surface-sunk`) — saffron and beet are reserved by ADR-009.
- T031 (RUN-2026-12-01-T031-PLAN): Check focus on `nav-logout` (button) and `nav-plan` (link) — they exist on every page with stable test ids.
- T031 (RUN-2026-12-01-T031-PLAN): Check "cards stack" geometrically (same left edge, second below first) — tests must not assert CSS classes.

## T040 Plan (RUN-2026-12-02-T040-PLAN)

- T040 (RUN-2026-12-02-T040-PLAN): AT-029 is `test_f28_model_picker.py` and AT-030 is `test_f29_recommended_model.py` (per epics.md); `test_f30` is AT-031 and stays pending for T041.
- T040 (RUN-2026-12-02-T040-PLAN): `provider-save` lives inside the swapped result wrapper (`#provider-test-result`) with the status and the model select — the Check key response must contain an enabled Save, and Save must be disabled server-side before a check.
- T040 (RUN-2026-12-02-T040-PLAN): `provider-model` wraps the whole line "Model: <model>" / "Model: none chosen" — ADR-014 and AT-031 read it that way; tests that read the bare model text are updated.
- T040 (RUN-2026-12-02-T040-PLAN): A new `ProviderService.active_name()` (linked and a model chosen) replaces `linked_name()` in classification, discovery and the plan page's AI flag — a model-less provider must make no calls and must not raise the classification-failed notice.
- T040 (RUN-2026-12-02-T040-PLAN): A model not in the key's chat list gives 422 with `error-model` reading "Choose a model from the list" (the PRD names no wording); the add form re-renders with the provider still unlinked.
- T040 (RUN-2026-12-02-T040-PLAN): `ModelChoices` and the selection rule live in `domain/modelchoice.py` (pure), and the service returns them — keeps the services free of family rules.
- T040 (RUN-2026-12-02-T040-PLAN): Anthropic `created_at` converts with `int(created_at.timestamp())`; Gemini `created` is None and `generates_content` reads the SDK's `supported_actions` — the SDK exposes the REST `supportedGenerationMethods` under that name.
- T040 (RUN-2026-12-02-T040-PLAN): The Choose model button renders as a link to `GET /settings/providers/<p>/model` (route is T041's); T040 adds no handler — the task puts its action out of scope.
- T040 (RUN-2026-12-02-T040-PLAN): The settings mockup predates the picker, so the model area follows design.md components (`field`, `btn`, status chip) rather than a mockup frame — nothing in the mockup shows a dropdown.
- T040 (RUN-2026-12-02-T040-PLAN): The `NONE_AVAILABLE`, `PROVIDER_VALID` and `MODEL_PICKED_LATER` messages are deleted and `PROVIDER_KEY_ACCEPTED`, `NO_CHAT_MODELS`, `MODEL_NOT_LISTED`, `MODEL_NOTICE` added — the old ones describe removed behaviour.
- T031 (RUN-2026-12-01-T031-PLAN): Origin test also requires at least one `.woff2` request from the live server — otherwise it could pass with fonts never loading.
- T031 (RUN-2026-12-01-T031-PLAN): Duplicate the short plan-creation flow in the new file rather than moving it to conftest — keeps the change small and existing tests untouched.
- T030 (orchestrator, Build): `test_f17_extra_option_shows_no_change` used a web recipe sharing nothing with the plan, which ADR-007 step 6 (binding) drops before placement. Keep the ADR and `services/suggestion.py` unchanged; Build adds `chicken` to that test's suggestion ingredients (`["chicken", "beef", "carrot", "onion"]`, still more than the 2 it could replace, so placement stays `none`). This fixture edit is deliberate; QA should not treat it as weakening the test.
- T031 (RUN-2026-12-01-T031-QA): The task Scope asks for a final visual comparison against the mockups, but the task's acceptance criteria do not list it. Build did not do it, and QA could not (no screenshot tooling in this role). Treated as a non-blocking spec question; the visual pass moves to a follow-up task. The correctness-pass nits on the browser tests are non-blocking.

## T032 QA (RUN-2026-12-01-T032-QA)

- T032 (RUN-2026-12-01-T032-QA): No automatic re-pick after a model 404 is per PRD 003 N1 ("removing and re-adding the provider picks again"); re-saving the linked provider with a blank key also re-picks. Spec question, non-blocking; auto re-pick needs a PRD/ADR-011 change.
- T032 (RUN-2026-12-01-T032-QA): Migration 0007 deleting every provider row when several exist and none (or a missing one) is active matches ADR-011 and the T032 plan decision. Spec question, non-blocking.
- T032 (RUN-2026-12-01-T032-QA): `provider-model` renders `Model: <name>`, which contradicts the plan decision ("must not hold other text"), ADR-013 and pending AT-022 (`== "m1"`). Non-blocking for T032; T033 must move the label outside the test-id element and update the three `"Model: ..."` integration assertions before enabling AT-022.
- T032 (RUN-2026-12-01-T032-QA): Unverified `PREFERRED_MODELS` names and the presence-only pick follow ADR-011; T039's smoke test confirms them. The correctness-pass finding is rejected for T032.
- T033 (RUN-2026-12-01-T033-PLAN): One adapter class per provider implements both ports through a shared `ClassifierMixin` in `clients/llm/base.py` (prompt, call, strict parse); each adapter supplies only `_complete_text(prompt)` — avoids three copies of the same flow and matches ADR-011 "same adapter classes".
- T033 (RUN-2026-12-01-T033-PLAN): `IngredientLabel` is defined in `domain/ingredients.py` (where ADR-012 puts it) and `RecipeToClassify` in `domain/models.py`; `resolve` is left to T036.
- T033 (RUN-2026-12-01-T033-PLAN): A reply entry is dropped whole when any field is invalid (a non-meal string in `meals`, a canonical name over 80 characters or holding a control character, a non-boolean `perishable`); an empty `meals` list is valid and means "not a meal" — strict parsing never repairs, and a dropped entry just means unclassified.
- T033 (RUN-2026-12-01-T033-PLAN): The first `LlmError` in a classification run stops the run (no further batches): a provider that fails once would otherwise cost up to 60 s per remaining batch on the plan path. `failed` is set; labels already stored by earlier batches stay.
- T033 (RUN-2026-12-01-T033-PLAN): A failed first-use model pick, or an unreadable stored key, also gives `failed=True` (cached labels still returned) so the notice explains why nothing new was classified.
- T033 (RUN-2026-12-01-T033-PLAN): `ClassificationResult` is `(meal_fit, ingredients, failed)` instead of a single `labels` field, since the two label kinds have different shapes; recipes whose cached `source_updated` no longer matches Mealie's `date_updated` are left out of `meal_fit` until reclassified.
- T033 (RUN-2026-12-01-T033-PLAN): The service reads recipe names, keys and `date_updated` from `recipe_cache` through repositories (no `Recipe.date_updated` field), after `LibraryService.refresh()` has run on the same request.
- T033 (RUN-2026-12-01-T033-PLAN): `FakeClassifier` builds a JSON reply and runs it through the real `parse_*` functions (hostile mode adds recipe text and extra fields), so the "labels only" tests exercise the real parser; it delegates `list_models` to `FakeUrlFinder` so `available_models` governs both.
- T033 (RUN-2026-12-01-T033-PLAN): The classify notice shows only while a provider is linked (the text names it), read from `plans.classification_failed`; the flag is set on create and recomputed on regenerate.
- T033 (RUN-2026-12-01-T033-PLAN): AT-022 (`test_f21_model_choice.py`) is enabled here, and the `Model:` label moves outside the `provider-model` element (carry-forward from T032 QA). All of `test_f27_classification.py` stays pending (AT-028 belongs to T038 as the backlog says); its first-request, cache, edited-recipe, failure, no-provider, hostile and provider-removal behaviours get integration tests now.
- T033 (RUN-2026-12-01-T033-PLAN): Classification is wired through a new optional `classification` keyword on `PlanService` (default None means skip), so existing constructions and the "client is required" signature test keep working.
- T033 (RUN-2026-12-01-T033-QA): Inline serial classification and re-requesting omitted or invalid labels without setting `failed` follow the plan's Risks and Build assumptions. Spec questions, non-blocking.
- T033 (RUN-2026-12-01-T033-QA): An unreadable stored key setting `failed` is the plan's recorded decision. Kept.
- T033 (RUN-2026-12-01-T033-QA): `data-testid="provider-picker"` on the providers panel while none is linked is an acceptable bridge for AT-022; T034 must move it to the real add form.
- T034 (RUN-2026-12-01-T034-PLAN): Remove prompts, Cancel and the Mealie Test button carry both an `href`/`action` and an htmx attribute — they work as plain links or forms without JavaScript at no cost.
- T034 (RUN-2026-12-01-T034-PLAN): Cards and Remove prompts render inside the same section partial through a `confirm_remove` flag — one swap target per section, and the HTMX and full-page paths share markup.
- T034 (RUN-2026-12-01-T034-PLAN): A saved Mealie connection or linked provider whose key is unreadable renders the form (not the card) with the unreadable message — the user must re-enter the key, which the existing flow and tests rely on.
- T034 (RUN-2026-12-01-T034-PLAN): A bodyless `POST /settings/mealie/test` (blank URL and key, one saved) tests the saved connection; with nothing saved it keeps its 422 — the card's Test button needs this.
- T034 (RUN-2026-12-01-T034-PLAN): HTMX Test validation failures return the status wrapper with 422 and the message in the error state; non-HTMX Test keeps `error-<field>` — wrapper-only applies to HTMX and existing tests pin the non-HTMX output.
- T034 (RUN-2026-12-01-T034-PLAN): The add form's picker re-renders the form with `GET /settings/providers?provider=<name>`, losing a typed key on that swap — re-pointing the post URL otherwise needs inline script, which the coding standard forbids. Without JavaScript the form posts to the preselected provider.
- T034 (RUN-2026-12-01-T034-PLAN): The add form keeps `provider-<selected>-form` and `provider-<selected>-api-key`, so existing browser flows keep working; the card adds the ADR-013 ids.
- T034 (RUN-2026-12-01-T034-PLAN): The provider card has no Test button (the task lists only Remove); the Mealie card's Test is PRD C2's stated assumption.
- T034 (RUN-2026-12-01-T034-PLAN): Delete status wording is `Mealie connection removed` — the PRD gives none.
- T034 (RUN-2026-12-01-T034-PLAN): Dead `.provider*` CSS is removed with the template that used it, and T033's `provider-picker` bridge on the panel is deleted — the test id moves to the real select.
- T034 (RUN-2026-12-01-T034-PLAN): `factory/backlog/acceptance.toml` flips `enabled` for AT-019 to AT-021 in this task, as T033 did for AT-022.
- T034 (RUN-2026-12-01-T034-QA): The correctness finding that a linked provider with an unreadable key shows the add form with no Remove contradicts no criterion but follows the plan's recorded decision (unreadable key renders the form). Spec question, non-blocking; a user with no key for that provider cannot unlink it, so a follow-up should offer Remove in the unreadable state (Mealie too).
- T034 (RUN-2026-12-01-T034-QA): The slice-5 by-hand screenshot comparison was not done by Build and `factory/validate screens` is not configured in `factory.toml`, so QA could not run it either. Non-blocking: no mismatch is evidenced, and CSS uses tokens only. The visual pass moves to a follow-up or the milestone review.
- T034 (RUN-2026-12-01-T034-QA): `PROVIDER_NOT_LINKED` is now unused (confirmed by grep); Remove and Cancel as styled anchors are real links to GET pages. Non-blocking nits.

## T035 Plan (RUN-2026-12-01-T035-PLAN)

- T035 (RUN-2026-12-01-T035-PLAN): The entry point `meal_fit(tags, classified_fit)` is composed from ADR-012's `tag_meal_fit` and `effective_meal_fit` — the task names one function, the ADR two; both are kept.
- T035 (RUN-2026-12-01-T035-PLAN): The planner takes `meal_fit: Mapping[str, frozenset[Meal]] | None` rather than a `PlannerRecipe.meal_fit` field — avoids reshaping `Recipe` for insights and suggestions; T036 owns the planner-input redesign.
- T035 (RUN-2026-12-01-T035-PLAN): `tags` is added with an empty default to `RecipeSummary`, `RecipeDetail` and `Recipe` — both client methods read them and the default keeps existing constructions valid.
- T035 (RUN-2026-12-01-T035-PLAN): The cache takes tags from `get_recipe` detail only — detail is refetched whenever `dateUpdated` changes, and Mealie bumps it on tag edits.
- T035 (RUN-2026-12-01-T035-PLAN): No backfill of tags for already-cached recipes — a forced refetch costs one request per recipe on upgrade; an edited recipe refreshes by itself.
- T035 (RUN-2026-12-01-T035-PLAN): `ClassificationService.labels()` returns stored labels with no LLM request for swap options — the options route must not call the provider.
- T035 (RUN-2026-12-01-T035-PLAN): Meal fit uses the slot's meal even when the slot being swapped is a leftover — a swap puts a cooked recipe there.
- T035 (RUN-2026-12-01-T035-PLAN): `PlanEditService` takes `classification` as an optional keyword (None means tags only) — `SuggestionService`'s construction stays unchanged and T038 can wire it.
- T035 (RUN-2026-12-01-T035-PLAN): Tag matching is case-insensitive with inner whitespace collapsed — the PRD says case-insensitive; collapsing stops `Not  a meal` slipping through.
- T035 (RUN-2026-12-01-T035-PLAN): `acceptance.toml` flips AT-023 to `enabled = true` with the marker removal — as T017, T033 and T034 did.

## T035 QA (RUN-2026-12-01-T035-QA)

- T035 (RUN-2026-12-01-T035-QA): The correctness finding that already-cached recipes keep `tags = []` (never backfilled, so a `Not a meal` tag set before the upgrade is ignored) follows the plan's recorded no-backfill decision. Spec question, non-blocking. Follow-up: the list endpoint now parses `tags` into `RecipeSummary`, so refresh could refetch detail when the summary's tags differ from the cache, at no extra request cost for unchanged recipes (needs the real-Mealie list to be confirmed to carry tags).
- T035 (RUN-2026-12-01-T035-QA): The findings that an approved web suggestion is refused with the "repeat" wording when its tags do not fit the slot, and that `SuggestionService` ignores AI labels, follow the plan's decision to leave suggestion meal fit to T038 (task Out of scope). Spec questions, non-blocking; T038 should add a distinct message and wire classification.
- T035 (RUN-2026-12-01-T035-QA): Build's addition of two recipes to `test_f22_untagged_library_without_ai_is_unchanged` departs from "markers removed, nothing else changed", but the original setup (2 recipes, 4 cooked slots, no-repeat 14) could not satisfy its own assertion with or without this task. Accepted: assertion and docstring are unchanged, so it is not a weakening. The PRD example setup should be corrected at the source.

## T036 Plan (RUN-2026-12-01-T036-PLAN)

- T036 (RUN-2026-12-01-T036-PLAN): `reuse_score(recipes, weights)` takes per-recipe name collections plus one name-to-weight mapping built by `name_weights` over the whole library — the ADR fixes a name's weight once per planning call, so the planner, insights and T038 must score with the same mapping or they disagree.
- T036 (RUN-2026-12-01-T036-PLAN): `resolve` lower-cases and collapses whitespace in a label's canonical name before use — the classifier's casing is not guaranteed and staples are matched in normalised form.
- T036 (RUN-2026-12-01-T036-PLAN): `plan_meals` gains `labels: Mapping[str, IngredientLabel] | None = None` and keeps T035's `meal_fit` mapping (not the ADR's `PlannerRecipe.meal_fit`) — avoids reworking a signature T035 just shipped.
- T036 (RUN-2026-12-01-T036-PLAN): `PlanOutcome.distinct` is replaced by `reuse` — the distinct count no longer matters in the objective, and nothing outside the planner tests reads it.
- T036 (RUN-2026-12-01-T036-PLAN): No `avoid_recipe_ids` parameter yet; the search compares a `(empties, reuse)` pair in one helper so T037 can insert the avoided count — the task assigns the parameter to T037.
- T036 (RUN-2026-12-01-T036-PLAN): `SuggestionService` placement (`suggestion.py`, `place`) stays on raw keys until T038; only the plan page's figures and the planner move to resolved names — T038 owns suggestion swaps and the task lists them out of scope.
- T036 (RUN-2026-12-01-T036-PLAN): The branch-and-bound upper bound is the per-meal maximum recipe weight, summed over remaining slots, minus the bound of leftover-claimed slots — admissible and O(1) per node.
- T036 (RUN-2026-12-01-T036-PLAN): `acceptance.toml` flips AT-024 to `enabled = true` with the marker removal — as T035 did for AT-023.
- T036 (RUN-2026-12-01-T036-PLAN): The one-slot history tests in `test_planner.py` stop asserting a specific recipe and assert the blocked one is absent — with one slot reuse is 0, so every allowed recipe ties and the seed decides.

## T037 Plan (RUN-2026-12-01-T037-PLAN)

- T037 (RUN-2026-12-01-T037-PLAN): The avoid set is a keyword argument `avoid_recipe_ids` of `plan_meals`, not a `PlanRequest` field — Regenerate builds no `PlanRequest` and `create` never needs it.
- T037 (RUN-2026-12-01-T037-PLAN): Only `recipe`-kind slots of the old plan feed the avoid set — leftovers repeat a recipe already counted and empty slots have none.
- T037 (RUN-2026-12-01-T037-PLAN): `PlanOutcome` gains `avoided: int = 0` as its last field — existing constructors stay valid and unit tests can assert the count.
- T037 (RUN-2026-12-01-T037-PLAN): The candidate loop's `break` becomes `continue` — the sort is now by (avoided, -gain), so a later candidate can still beat the best.
- T037 (RUN-2026-12-01-T037-PLAN): No migration; the avoid set is derived from the old plan's stored slots at regenerate time, so pre-upgrade plans work unchanged.
- T037 (RUN-2026-12-01-T037-PLAN): AT-026 is enabled in `acceptance.toml` with the marker removal, as T035 and T036 did.

## T038 Plan (RUN-2026-12-02-T038-PLAN)

- T038 (RUN-2026-12-02-T038-PLAN): A suggestion's meal fit comes from the AI label only, and an unclassifiable one fits every meal — `ScrapePreview` has no tags and classification failure must never block.
- T038 (RUN-2026-12-02-T038-PLAN): The meal-fit check applies to fill targets as well as swap targets — the task says a suggestion's slot must fit its meal.
- T038 (RUN-2026-12-02-T038-PLAN): The old "shares no key and no empty slot, then drop" rule is removed — AT-025 requires a no-gain suggestion to stay as an extra option (`none`).
- T038 (RUN-2026-12-02-T038-PLAN): Swap scoring uses library-wide `name_weights` plus the suggestion's names — the ADR fixes one weight per name per planning call, so planner, insights and swaps must agree.
- T038 (RUN-2026-12-02-T038-PLAN): One classification request per scraped suggestion, storing only its ingredient labels — recipe-level labels need a Mealie id the suggestion does not have yet.
- T038 (RUN-2026-12-02-T038-PLAN): `ClassificationService.classify_suggestion` never raises and does not touch `plans.classification_failed` — that flag describes library classification at generation time.
- T038 (RUN-2026-12-02-T038-PLAN): Approving an imported suggestion is not newly refused on meal fit (the new recipe has no label until the next Generate); the distinct refusal message from T035 QA stays out of scope.
- T038 (RUN-2026-12-02-T038-PLAN): `SuggestionService` takes `classification` as an optional keyword, as `PlanEditService` did in T035 — existing constructions keep working.
- T038 (RUN-2026-12-02-T038-PLAN): `acceptance.toml` flips AT-025 and AT-028 to `enabled = true` with the marker removal, as T035 to T037 did.
- T038 (RUN-2026-12-02-T038-QA): Correctness-pass findings that a zero-overlap suggestion is stored as an unplaced card (suggestion.py:311, :359) contradict AT-025 example 2 and C5b, so they are spec questions, non-blocking; the plan's removal of the overlap drop rule stands.
- T038 (RUN-2026-12-02-T038-QA): A classifier reply that omits the suggestion's id is treated like a classification failure (fits every meal), per the plan's "classification never blocks" decision; revisit in a hardening follow-up.
- T039 (RUN-2026-12-02-T039-PLAN): Nine smoke tests via parametrisation (models, classification, search per provider) — a wrong model name must not hide a classification failure.
- T039 (RUN-2026-12-02-T039-PLAN): The smoke check requires every `PREFERRED_MODELS` entry in `list_models()`, not just the first — F21 falls back through the list, so a wrong later name is a latent bug.
- T039 (RUN-2026-12-02-T039-PLAN): The env-var `pytest.skip` in smoke tests stays — a missing key is an environment condition, not pending work.
- T039 (RUN-2026-12-02-T039-PLAN): The "best guesses until T039" comments are left alone — only a human run with real keys can confirm the names.
- T039 (RUN-2026-12-02-T039-PLAN): The settings.png check is automated only for visibility, no overflow, 44 px targets and same-origin requests; the pixel comparison is manual — no image-diff dependency is allowed.
- T039 (RUN-2026-12-02-T039-PLAN): Browser tests go in a new `tests/browser/test_settings_cards.py`, and a real bug they expose is reported, not fixed — behaviour changes are out of scope.
- T039 (RUN-2026-12-02-T039-BUILD): Overrides the previous line for the 375 px overflow. The task exists to make the settings browser flow pass at phone width, and the PRD requires no horizontal scroll. Build fixes the CSS (app.css only, no behaviour change). Any further layout bugs the 375 px test finds are fixed the same way.

## Increment 4 Decomposition (RUN-2026-12-02-PROJECT-DECOMP)

- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): The PRD's single milestone becomes M5, unchanged, in five tasks (T040 to T044). Removing the fixed model list touches adapters, service, routes, fakes and fixtures together, so T040 carries Check key, the dropdown and the recommendation, and T041 to T043 follow.
- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): AT-019, AT-022 and AT-027 are marked superseded (by AT-029, AT-029 and AT-032), as AT-009 was in increment 3: only the named tests are removed and the rest of each file stays. AT-021 is not superseded because its assertions still hold.
- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): AT-009 is already superseded, so it cannot be superseded again. T040 removes its `test_f02_valid_key_shows_valid` ("Valid" is now "Key accepted — choose a model"), covered by AT-029. This is intake Conflict 1; a reviewer should confirm the factory accepts the removal.
- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): `FakeUrlFinder.models` defaults to models `m1` (newer) and `m2` with no recommended-family name, so `link_provider` selects `m1` and the unlisted `model == "m1"` assertions keep passing unchanged. New tests set `models` explicitly.
- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): Pending tests use helpers added to `tests/acceptance/helpers.py` (`model_info`, `check_key`, `link_with_model`, `model_options`, `selected_model`); `model_info` imports `ModelInfo` lazily so pending files collect before T040. N2 tests need a `reset_tags_reread` fixture, added by T043.
- Increment 4 (RUN-2026-12-02-PROJECT-DECOMP): The intake's "save with no model still checks the key" resolution is covered by AT-029 tests, and the none-chosen cases (card, plan notice, Choose model) are split between AT-029 (T040) and AT-031 (T041).
- T043 (RUN-2026-12-02-T043-PLAN): Only a failed per-recipe detail fetch (`MealieApiError`) counts as a re-read failure and leaves the flag false; list-page skips are not detail reads and do not — the flag is about tags that detail reads supply. Auth and unreachable errors still fail the whole refresh as today, so the flag stays false.
- T043 (RUN-2026-12-02-T043-PLAN): `LibraryService` exposes the result as a public attribute `detail_failed: bool` (beside `problems`) and `refresh` keeps returning the recipes — avoids changing every caller's return type.
- T043 (RUN-2026-12-02-T043-PLAN): The flag logic lives in one `PlanService._refresh_library()` helper used by both `create` and `regenerate`; it sets the flag through `SettingsRepository.mark_tags_reread_done()` and commits at once, so a later failure in the same request does not lose it.
- T043 (RUN-2026-12-02-T043-PLAN): `reset_tags_reread` is a fixture returning a callable (the acceptance tests call `reset_tags_reread()` mid-test); it depends on `app` and uses `app.state.session_factory`, sets the flag false and sets cache `tags` to `[]`. The saved copy has no separate categories column (categories merge into `tags`, C4), so emptying `tags` is emptying both.
- T043 (RUN-2026-12-02-T043-PLAN): In the full re-read a recipe whose detail fails keeps its old cache row untouched; it is added to `problems` as today.

## T043 QA (RUN-2026-12-02-T043-QA)

- T043 (RUN-2026-12-02-T043-QA): The correctness finding that list-page skips are never re-read but the flag can still be set contradicts the recorded T043 plan decision that only per-recipe detail failures count. It is a spec question and non-blocking, and the decision stands. Its stale-cache scenario does not happen: a list item that does not parse is missing from `present`, so `delete_missing` removes its cache row (as T023 QA recorded), and no untagged copy reaches the planner.
- T043 (RUN-2026-12-02-T043-QA): If one recipe's detail read fails every time, the flag stays false and every plan does the full library read. This follows ADR-014's unbounded "retried next plan". It is Medium and non-blocking: plans stay correct and only Mealie load and latency suffer. Bounding the retry needs an ADR-014 amendment, so it is listed as a follow-up.

## T041 Plan (RUN-2026-12-02-T041-PLAN)

- T041 (RUN-2026-12-02-T041-PLAN): Both model routes render errors as 200 with the resting card (an unlisted model on POST is 422) — AT-031 wants the card shown unchanged and HTMX does not swap 4xx responses by default.
- T041 (RUN-2026-12-02-T041-PLAN): `choices_for_stored` reuses `check_key(provider, "")` (a blank key resolves to the stored one) rather than duplicating key resolution and the no-chat-models handling.
- T041 (RUN-2026-12-02-T041-PLAN): `change_model` updates `chosen_model` only, through a new `LlmProviderRepository.set_model`, not `upsert`, so the encrypted key is not rewritten.
- T041 (RUN-2026-12-02-T041-PLAN): Change model on a provider that is not linked renders the section unchanged and `change_model` refuses; these routes never link a provider.
- T041 (RUN-2026-12-02-T041-PLAN): The model dropdown becomes one shared partial `provider_model_field.html` used by Check key and Change model — one markup in one place.
- T041 (RUN-2026-12-02-T041-PLAN): The card is in its editing state when `entry.options` is present; no separate flag is needed.

## T042 Plan (RUN-2026-12-02-T042-PLAN)

- T042 (RUN-2026-12-02-T042-PLAN): The 400 and 404 mapping is keyed on `model is not None` in each adapter's `_translate` — only search and classification pass a model, so `list_models` and `check_key` keep their errors.
- T042 (RUN-2026-12-02-T042-PLAN): Gemini's bad-key check stays ahead of the 400 branch — a revoked key must not be reported as an unsuitable model.
- T042 (RUN-2026-12-02-T042-PLAN): Existing adapter tests asserting the old 404 wording or "400 is unavailable" are updated — ADR-014 changes exactly that behaviour.
- T042 (RUN-2026-12-02-T042-PLAN): The unused `slots` import in f26 and `import pytest` in f31 are removed along with the superseded test and skip markers — lint requires it.
- T042 (RUN-2026-12-02-T042-PLAN): `FakeClassifier` reads `missing_models` and `rejected_models` from its `finder` — one setting covers search and classification, as the f31 contract describes.

## T042 QA (RUN-2026-12-02-T042-QA)

- T042 (RUN-2026-12-02-T042-QA): Every 400 on a web-search or classification request keeps mapping to `LlmModelRejectedError`, including 400s unrelated to the model (such as low credit) — PRD C3 and ADR-014 require it; the correctness-pass finding is not sent back to Build.

## T044 Plan (RUN-2026-12-02-T044-PLAN)

- T044 (RUN-2026-12-02-T044-PLAN): The browser flow is a new test in `tests/browser/test_settings_cards.py` with its own fake model list — the default fake has no family marker, so it cannot show a recommendation being selected.
- T044 (RUN-2026-12-02-T044-PLAN): The browser flow uses the `openai` provider with invented ids, the recommended one not newest — this separates "recommended selected" from "first selected".
- T044 (RUN-2026-12-02-T044-PLAN): The smoke tests fail when a provider has no recommended model, with no fallback to the newest — the task asks to confirm the recommended model, and a fallback would hide that none exists.
- T044 (RUN-2026-12-02-T044-PLAN): A web-search smoke request "completes" when it raises no `LlmError`; an empty URL list still passes — a live search may find nothing, and the T020 position stands.
- T044 (RUN-2026-12-02-T044-PLAN): "44 px targets" covers selects and the key input as well as buttons and button links — the model dropdown is the new control.
- T044 (RUN-2026-12-02-T044-PLAN): The settings mockup binds only for section layout, card, field and button styling — its provider rows are superseded by ADR-013 and ADR-014.

## T049 Plan (RUN-2026-12-02-T049-PLAN)

- T049 (RUN-2026-12-02-T049-PLAN): Check key moves into `provider_status.html` instead of being repositioned by CSS — document order, tab order and AT-038 then agree with the screen.
- T049 (RUN-2026-12-02-T049-PLAN): The button gets `id="provider-check-key"` — htmx restores keyboard focus by id after the swap replaces it.
- T049 (RUN-2026-12-02-T049-PLAN): Both provider button rows stay side by side on phones, overriding the stacked `.actions` rule — PRD C5 says one row, and two short buttons fit at 375px.
- T049 (RUN-2026-12-02-T049-PLAN): On phones the two buttons share the row width equally — keeps large touch targets.
- T049 (RUN-2026-12-02-T049-PLAN): The Change model form's desktop arrangement is unchanged — it already keeps dropdown, then Save and Cancel in one row.
- T049 (RUN-2026-12-02-T049-PLAN): The Add form gets a `--space-4` gap between its blocks — matches the mockup and separates the row from the dropdown.
- T049 (RUN-2026-12-02-T049-PLAN): A focused browser test is added here, not left to T052 — the typed-key and Enter criteria need JavaScript running to be proved.

## T048 Plan (RUN-2026-12-02-T048-PLAN)

- T048 (RUN-2026-12-02-T048-PLAN): Remove `import pytest` from the AT-037 file along with the skip marker — it would be unused and fail lint; no assertion changes.
- T048 (RUN-2026-12-02-T048-PLAN): Flip AT-037 to `enabled = true` in `acceptance.toml` in this task — earlier tasks did the same and the manifest tracks what is on.
- T048 (RUN-2026-12-02-T048-PLAN): Keep `PlanView.exhaustive` — the task removes only the display, and the field mirrors the stored flag that stays.
- T048 (RUN-2026-12-02-T048-PLAN): The mockup criterion covers only the absence of the notice and no leftover gap — other differences from the plan mockups are outside this task's scope.

## T048 QA (RUN-2026-12-02-T048-QA)

- T048 (RUN-2026-12-02-T048-QA): Keep `PlanView.exhaustive` although the correctness pass found it is now unread — keeping it was the plan's decision and it changes no behaviour (spec question, non-blocking).

## T047 plan (RUN-2026-12-02-T047-PLAN)

- T047 (RUN-2026-12-02-T047-PLAN): `run.seen` is the excluded-URL list, filled before the drop rules in normalised form; unnormalisable URLs are left out — one set, same drop behaviour, and such URLs can never be stored.
- T047 (RUN-2026-12-02-T047-PLAN): On a search or Mealie error, auto-import notes are not shown, only the error — the task says "shows only the error", matching today's Mealie-error behaviour.
- T047 (RUN-2026-12-02-T047-PLAN): Find more also sends the plan's stored suggestion URLs as excluded — ADR-016 says every URL seen for the plan; URLs dropped earlier are not stored, so not resent.
- T047 (RUN-2026-12-02-T047-PLAN): The log names the provider id and a model from a new `ProviderService.active_model()` — no other way to name the model without handling the key.
- T047 (RUN-2026-12-02-T047-PLAN): The shortfall uses the existing neutral status style with no markup change — neither success nor failure; other mockup differences predate this task.
- T047 (RUN-2026-12-02-T047-PLAN): Remove the unused `import pytest` with the AT-035 skip markers and set AT-035 `enabled = true` — lint would fail otherwise, and the manifest tracks what is on.

## T046 plan (RUN-2026-12-02-T046-PLAN)

- T046 (RUN-2026-12-02-T046-PLAN): A `None` classifier is logged as `error=NoClassifier`, step `recipes` — the PRD wants every failure logged and there is no exception class to name.
- T046 (RUN-2026-12-02-T046-PLAN): The log names the provider id, not the display name — matches the T047 web-search log.
- T046 (RUN-2026-12-02-T046-PLAN): If both failure flags were set, the recipe message wins — ADR-016 says at most one is set and `classify-notice` holds one message.
- T046 (RUN-2026-12-02-T046-PLAN): A suggestion whose meal request fails still requests ingredient labels and may log twice — keeps today's behaviour, one warning per failure.
- T046 (RUN-2026-12-02-T046-PLAN): Suggestion keys are split on a cut-off but not pre-batched at 80 — ADR-016 asks only for splitting there.
- T046 (RUN-2026-12-02-T046-PLAN): The first single item still cut off ends the step without trying its siblings — the run already ends at the first failure.
- T046 (RUN-2026-12-02-T046-PLAN): No markup or CSS change for the new notice — the existing status component applies and `plan-review.png` shows no classification notice.

## T046 QA (RUN-2026-12-02-T046-QA)

- T046 (RUN-2026-12-02-T046-QA): A single item still cut off keeps ending the run, although later items are then never requested — ADR-016 decided it (spec question, non-blocking).
- T046 (RUN-2026-12-02-T046-QA): Anthropic `model_context_window_exceeded` is not treated as a cut-off — ADR-016 names `max_tokens` only and our requests are small (spec question, non-blocking).

## T050 plan (RUN-2026-12-02-T050-PLAN)

- T050 (RUN-2026-12-02-T050-PLAN): The reporter protocol lives in `services/progress.py`, not `plan_run.py` — defining it in `plan_run` would make an import cycle.
- T050 (RUN-2026-12-02-T050-PLAN): The reporter has `planned(plan_id)` — the registry needs the id as soon as the plan exists, for the redirect and T051's list.
- T050 (RUN-2026-12-02-T050-PLAN): AI-off skips are set before the work starts, target-0 skips after building — the target depends on the empty slots.
- T050 (RUN-2026-12-02-T050-PLAN): A failure with no step running marks the first waiting step, else the last — the overlay must always show a failed step.
- T050 (RUN-2026-12-02-T050-PLAN): A follow-up search failure leaves `check` done; a first-request failure skips it — ADR-015 names only the `search` state.
- T050 (RUN-2026-12-02-T050-PLAN): Overlay titles are "Making your plan" and "Regenerating your plan" — the PRD gives none and a dialog needs a name.
- T050 (RUN-2026-12-02-T050-PLAN): State words are Waiting, Running, Done, Skipped, Warning, Failed — they mirror the PRD's state names.
- T050 (RUN-2026-12-02-T050-PLAN): The warning step uses `--saffron` and `--saffron-tint` — the PRD asks for amber and no other amber token exists, although saffron otherwise means shared ingredients.
- T050 (RUN-2026-12-02-T050-PLAN): Finished and unknown runs answer 204 with `HX-Redirect` — no body is needed.
- T050 (RUN-2026-12-02-T050-PLAN): Synchronous Regenerate and Find more clear the stored message when they show a result — otherwise it would show a second time.
- T050 (RUN-2026-12-02-T050-PLAN): `run_regenerate` and its step reporting are built now; HTMX Regenerate stays synchronous until T051 — only its overlay is out of scope.
- T050 (RUN-2026-12-02-T050-PLAN): The Make plan button sets `hx-validate="true"` — keeps the browser's field checks that a native submit gave.

## T050 QA (RUN-2026-12-02-T050-QA)

- T050 (RUN-2026-12-02-T050-QA): The whole overlay is still replaced on every poll, although this can restart the spinner, reset scroll and re-announce the dialog — ADR-015 decided outerHTML self-polling (spec question, non-blocking).

## T051 plan (RUN-2026-12-02-T051-PLAN)

- T051 (RUN-2026-12-02-T051-PLAN): A regenerate run is created with `sort` already `skipped` — the first overlay must show it, and AT-040 reads it before the job runs.
- T051 (RUN-2026-12-02-T051-PLAN): `GET /plans` reads the plans before asking the registry which to hide — the other order can list an active run's plan.
- T051 (RUN-2026-12-02-T051-PLAN): "Newest first" is by creation time, then id, not start date — the user is looking for the plan just made.
- T051 (RUN-2026-12-02-T051-PLAN): Only an active Make plan run hides a plan; one being regenerated or left by a failed run is listed — it exists and can be opened.
- T051 (RUN-2026-12-02-T051-PLAN): List wording is "Your plans", "No plans yet", "Plan your meals", link "See your plans" — the PRD gives none.
- T051 (RUN-2026-12-02-T051-PLAN): `plans-link` sits below the plan form — it leaves the mockup layout above it unchanged.
- T051 (RUN-2026-12-02-T051-PLAN): The plan list is not paginated or limited — the scope is date range and link only.
- T051 (RUN-2026-12-02-T051-PLAN): A small browser layout test covers the Regenerate overlay and the list — QA needs screenshots; the full flows remain T052's.

## T045 plan (RUN-2026-12-02-T045-PLAN)

- T045 (RUN-2026-12-02-T045-PLAN): Plain strings are read by a scrape-only `_scrape_line` wrapper; `_ingredient_line` (also used by recipe detail) is unchanged — the task puts how recipe detail is read out of scope.
- T045 (RUN-2026-12-02-T045-PLAN): Only string entries are trimmed; object entries keep today's text exactly — the task says objects are read as today.
- T045 (RUN-2026-12-02-T045-PLAN): The fake's switch is a public attribute `FakeMealie.scrape_object_entries = False` — matches the fake's attribute-style helpers such as `pages`.
- T045 (RUN-2026-12-02-T045-PLAN): The recorded reply is written by hand in schema.org shape (`@context`, `@type`, `name`, `url`, `recipeYield`, `recipeIngredient`, `recipeInstructions`, no `recipeServings`) from the intake's strings — no live capture is available to the factory.
- T045 (RUN-2026-12-02-T045-PLAN): The fixture's first ingredient string matches AT-034's `LINES[0]` byte for byte — the fixture and the acceptance test describe the same reply.

## T045 QA (RUN-2026-12-02-T045-QA)

- T045 (RUN-2026-12-02-T045-QA): Untidy ingredient keys from free-text scrape lines (e.g. "salt, to taste" not matching a `salt` staple) are a spec question, non-blocking — the task, ADR-017 and the plan put the parser out of scope, and object `note` text already used the same parser; parser hygiene is a follow-up.
- T045 (RUN-2026-12-02-T045-QA): Scrape previews read only `recipeServings`, so schema.org replies with only `recipeYield` give no serving count — the intake chose `recipeServings` with missing meaning `people` (spec question, non-blocking); revisit after T052's live smoke run.

## T052 plan (RUN-2026-12-02-T052-PLAN)

- T052 (RUN-2026-12-02-T052-PLAN): Browser flows hold the web-search step by wrapping `FakeUrlFinder.find_recipe_urls` with an `Event` on the real worker thread — it holds a run mid-way and needs no change to the fakes.
- T052 (RUN-2026-12-02-T052-PLAN): The new flows go in `tests/browser/test_run_flows.py` and the existing overlay tests stay — they cover geometry and states the flows do not repeat.
- T052 (RUN-2026-12-02-T052-PLAN): The existing button-row browser test is extended rather than duplicated — it already proves the row at both widths.
- T052 (RUN-2026-12-02-T052-PLAN): The smoke test is parametrised over the three providers, each skipping without its key — "a provider key" means whichever the human has.
- T052 (RUN-2026-12-02-T052-PLAN): The smoke test uses the synchronous `POST /plans` — it runs the same `run_create` as the overlay run without polling or waits.
- T052 (RUN-2026-12-02-T052-PLAN): The smoke test plans one dinner starting tomorrow with default settings — low cost, and the suggestion target is still above zero.
- T052 (RUN-2026-12-02-T052-PLAN): Mockup copy and size differences decided in T029 and T051 are not reopened — the task allows only layout fixes.
- T052 (RUN-2026-12-02-T052-PLAN): A short README paragraph documents the new smoke variables — a hand-run test needs to be findable.

## T059 plan (RUN-2026-12-03-T059-PLAN)

- T059 (RUN-2026-12-03-T059-PLAN): Raw-key matching is `shared_ingredients` in `domain/suggestions.py`, built on the shared resolver — unit-testable and keeps reuse logic out of the service and template.
- T059 (RUN-2026-12-03-T059-PLAN): Non-shared spans omit `data-shared` rather than carry `"false"` — the task says others do not carry it.
- T059 (RUN-2026-12-03-T059-PLAN): The design standard is not edited; `data-shared` is noted for a later standards update — the task's scope does not clearly permit editing standards.
- T059 (RUN-2026-12-03-T059-PLAN): Highlighting on reviewed cards keeps the current rule — how reuse is worked out is out of scope.
- T059 (RUN-2026-12-03-T059-PLAN): The staple case is tested at unit and integration level, not in the acceptance file — the delivering task only removes skip markers there.
- T059 (RUN-2026-12-03-T059-QA): `shared_ingredients` stays in `domain/suggestions.py` — the "plan figures come from `domain/insights.py`" rule covers summary, slot chips and savings; card highlighting is a membership view built on the shared resolver, so the plan decision stands (spec question, non-blocking).

## T056 plan (RUN-2026-12-03-T056-PLAN)

- T056 (RUN-2026-12-03-T056-PLAN): Slot states are reloaded only after a placed auto-import — ADR-019 says "placed", and an unplaced one changes no slot.
- T056 (RUN-2026-12-03-T056-PLAN): The imported recipe's `resolved` entry uses the suggestion's fit names — placement and classification already worked them out; the new Mealie keys have no labels yet.
- T056 (RUN-2026-12-03-T056-PLAN): Only this run's pending suggestions have virtual placements re-applied; earlier pending ones stay claimed only — they never had one.
- T056 (RUN-2026-12-03-T056-PLAN): The status line and `find-more` form sit after the `suggestions` section in all cases — one copy of each in the template.
- T056 (RUN-2026-12-03-T056-PLAN): The mockup check covers the existing cards and Find more's placement only — the mockup has no Find more control, and its separate page is out of scope.
- T056 (RUN-2026-12-03-T056-QA): A pending suggestion keeps its stored placement and target when a later auto-import's leftovers take that slot — re-targeting stored rows is out of scope and approval reports the change (spec question, non-blocking).
- T056 (RUN-2026-12-03-T056-QA): Find more stays visible and shows no message when there is nothing to search for — the task requires the button on every plan with AI on and does not change what it does (spec question, non-blocking).

## T057 plan (RUN-2026-12-03-T057-PLAN)

- T057 (RUN-2026-12-03-T057-PLAN): A failed read-back is a new `ReviewOutcome.READBACK_FAILED`, and the routes render a `status_text` property that is None for it — the message shows only on the card, handlers stay one call, and `message` stays `str`.
- T057 (RUN-2026-12-03-T057-PLAN): `readback_error` stores only the error's `user_message`; the card sentence is formatted from `SUGGESTION_READBACK_FAILED` when the view is built — title and wording live in one place.
- T057 (RUN-2026-12-03-T057-PLAN): The card message is a neutral `role="status"` paragraph between the figures and the actions, with `overflow-wrap: anywhere` — the mockup has no such state, saffron and danger have other meanings, and errors can contain long URLs.
- T057 (RUN-2026-12-03-T057-PLAN): `FakeMealie` gains `fail_import_on(url)` and no read time-out helper — AT-048 times out through its own transport, and existing "import failed" tests need a true import-request failure now that a read-back failure keeps the suggestion.
- T057 (RUN-2026-12-03-T057-PLAN): A successful second Approve of a former auto-import sets `approved` — the increment 6 intake says so and AT-048 asserts it.
- T057 (RUN-2026-12-03-T057-PLAN): An auto-import whose read-back fails is logged at warning with its URL and error text — this matches the existing dropped-import log and holds no secret.
- T057 (RUN-2026-12-03-T057-QA): After Regenerate, an unread import (slug stored, read-back still failing) is deleted as ADR-018 decides, so if Mealie keeps failing to return that recipe a later search can import its URL again — spec question, non-blocking; needs a persistent detail-read failure, and keeping such URLs out of later searches would need an ADR-018 amendment.

## T058 plan (RUN-2026-12-03-T058-PLAN)

- T058 (RUN-2026-12-03-T058-PLAN): A "Nothing new to save" save sets the plan to `saved` — all of ADR-018's conditions hold there, and a plan left `partial` by the upgrade or by clearing a failed slot would otherwise never leave it.
- T058 (RUN-2026-12-03-T058-PLAN): The plan status is decided from the recipes still left to add, not from `list_error` — it is the ADR's wording, and a failed creation or addition always leaves a recipe to add.
- T058 (RUN-2026-12-03-T058-PLAN): The `0011` backfill is raw SQL with ids in date then slot-id order — revisions must not depend on current models, and the record is only tested for membership.
- T058 (RUN-2026-12-03-T058-QA): The `0011` backfill counts only `saved` recipe slots, as ADR-018 says, so a recipe that reached the list before the upgrade and whose slot was edited (now `pending`) is added again on the next save — spec question, non-blocking; the code before T058 re-added such rows too, so it is no regression, and covering it would need an ADR-018 amendment (for example, counting every recipe slot with a stored entry id).
- T058 (RUN-2026-12-03-T058-QA): A list deleted by hand in Mealie, or a saved recipe deleted there, makes every later save retry the addition, report "Shopping list failed" and keep the plan `partial` — spec question, non-blocking; it follows ADR-018's retry rule and the task's out-of-scope list, and recreating a missing list would need a new decision.

## T055 plan (RUN-2026-12-03-T055-PLAN)

- T055 (RUN-2026-12-03-T055-PLAN): A stored non-ASCII Mealie key makes `connection()` return None — the plan pages and the run thread build clients from it, and treating it like an unreadable key avoids a 500 there.
- T055 (RUN-2026-12-03-T055-PLAN): A stored non-ASCII provider key makes `finder()` and `classifier()` return None — same treatment as an unreadable key; Check key and Change model show the message.
- T055 (RUN-2026-12-03-T055-PLAN): The message is shown in the status line, not as an `api_key` field error, with status 200 — ADR-019 calls it an ordinary failed check and the acceptance tests read the status line.
- T055 (RUN-2026-12-03-T055-PLAN): The settings page's initial status for a stored non-ASCII key is unchanged — the PRD asks for the message when the key is checked or used from Settings, not on page load.
- T055 (RUN-2026-12-03-T055-QA): A stored non-ASCII provider key with a chosen model makes Make plan and Find more skip web search with no note and classification report only its generic failure, while AI still shows as on — spec question, non-blocking; it is the "same treatment as an unreadable key" the plan decided (criterion 6), the run failed outright before T055, and telling the user on the plan page to paste the key again would need a new decision.
- T055 (RUN-2026-12-03-T055-QA): The Mealie and provider settings cards keep their normal initial status ("Connection saved", "Key saved") for a stored non-ASCII key until Test connection, Check key or Change model is pressed — spec question, non-blocking; it follows the plan's recorded decision, and PRD 006 C7 asks for the message on those actions only.

## T053 plan (RUN-2026-12-03-T053-PLAN)

- T053 (RUN-2026-12-03-T053-PLAN): Only string entries of a `recipeYield` list are read, and the first one holding a number decides, even if it is 0 — the ADR names a string or list of strings, and "0 gives none".
- T053 (RUN-2026-12-03-T053-PLAN): A `recipeYield` digit run longer than 6 characters gives no servings — page-controlled text must not overflow the SQLite integer or `int()` and break a plan run.
- T053 (RUN-2026-12-03-T053-PLAN): The second measure is removed only when both a quantity and a unit were matched first — ADR-019 says "after the first quantity and unit".
- T053 (RUN-2026-12-03-T053-PLAN): A `/` ends a unit only when a quantity follows it — this covers `500 g/1 lb` without turning `can/tin tomatoes` into `/tin tomatoes`.
- T053 (RUN-2026-12-03-T053-PLAN): A second quantity with no recognised unit or `"` must be followed by a space or the end of the line — otherwise an unknown unit would be left glued to the name.
- T053 (RUN-2026-12-03-T053-PLAN): `FakeMealie` sends `recipeYield` as `"<n> servings"` with no switch for other shapes — it matches the recorded reply, and tests needing other shapes script their own reply.
- T053 (RUN-2026-12-03-T053-PLAN): The existing recorded-reply assertion `servings is None` becomes `== 6` — the task requires it.
- T053 (RUN-2026-12-03-T053-QA): A second measure whose unit is not in `_UNITS` loses only `/ <quantity>` and keeps its unit (`1 cup / 8 fl oz milk` → `fl oz milk`) — spec question, non-blocking; ADR-019 makes the unit optional, the plan lists unknown units as out of scope, and such lines were as bad or worse before T053.

## T054 plan (RUN-2026-12-03-T054-PLAN)

- T054 (RUN-2026-12-03-T054-PLAN): The fix changes only how `_library` computes `totals`; no tighter bound is added — ADR-019 rejects one as not needed for correctness.
- T054 (RUN-2026-12-03-T054-PLAN): The 3,000 cases run in one looping test in `tests/unit/test_planner_bound.py`, allowed to exceed the 50 ms unit guideline — the task asks for a unit test of that size, and 3,000 parametrised items would swamp the test report.
- T054 (RUN-2026-12-03-T054-PLAN): The random cases also vary the no-repeat window, history and meal fit — these shape the search space that "complete" covers, including when slots are empty.
- T054 (RUN-2026-12-03-T054-PLAN): The test fixes `monotonic` and keeps the default node budget, and requires every case to be complete — the result must not depend on machine speed, and no case may pass by being skipped.

## T060 plan (RUN-2026-12-03-T060-PLAN)

- T060 (RUN-2026-12-03-T060-PLAN): `save_parsed_ingredients` takes `IngredientUpdate(index, text, parsed)` rather than a full list — the client keeps the raw lines, and the service names only the lines it parsed.
- T060 (RUN-2026-12-03-T060-PLAN): A line that changed or gained a food between the read and the save makes the save a parse failure — it avoids overwriting an edit made in Mealie meanwhile.
- T060 (RUN-2026-12-03-T060-PLAN): The parser gets the line text `get_recipe` already maps (note, display, original text) — one rule for line text, and imports store it in the note.
- T060 (RUN-2026-12-03-T060-PLAN): A line with no food creates no unit — it is saved with no unit, so one would be orphaned.
- T060 (RUN-2026-12-03-T060-PLAN): The suffix flag is `ReviewResult.unparsed` — auto-import must add a note even when placed, without matching message text.
- T060 (RUN-2026-12-03-T060-PLAN): Later suggestions in a run still score an auto-imported recipe by its preview names — the T056 decision stands; new food keys have no labels yet.
- T060 (RUN-2026-12-03-T060-PLAN): Run notes are still dropped when a later outage or auth error stops the run — changing run status handling is out of scope.
- T060 (RUN-2026-12-03-T060-PLAN): `FakeMealie` keeps today's detail shape for `add_recipe` recipes and uses the full line shape only for imported or patched ones — an existing unit test asserts the old dict exactly.
- T060 (RUN-2026-12-03-T060-PLAN): Contract recipes are set up with the existing full-recipe `PUT`, not a notes-only `PATCH` — v2.8 is recorded as rejecting a partial PATCH, and setup is not under test.

## T062 plan (RUN-2026-12-03-T062-PLAN)

- T062 (RUN-2026-12-03-T062-PLAN): A `block_site`/`allow_site` flag counts only when the field equals `on` — that is what the checkbox sends, and other values need no new validation error.
- T062 (RUN-2026-12-03-T062-PLAN): A flag posted for a URL with no valid site is ignored and the action runs as unticked — ADR-022 gives such cards no checkbox, so only a hand-made request can send it.
- T062 (RUN-2026-12-03-T062-PLAN): The two card actions are stacked, each button with its checkbox beside it — both labelled pairs do not fit side by side in a card, and the task asks for "beside its button".
- T062 (RUN-2026-12-03-T062-PLAN): A pending card waiting for read-back shows both checkboxes — it is pending; ticked Deny on it answers "Already imported, so it can't be denied" and changes nothing.
- T062 (RUN-2026-12-03-T062-PLAN): `list_site` lives in `domain/domains.py` — the card label and the service must derive the same value.
- T062 (RUN-2026-12-03-T062-QA): A card waiting for read-back offers "Block <site>" but ticked Deny does not block the site — spec question, non-blocking; ADR-022 puts the checkboxes on every pending card and the "already" answers change nothing, so the code stands.
- T062 (RUN-2026-12-03-T062-QA): Ticked Deny of `x.com` also denies pending `m.x.com` cards even with a narrower allow entry — spec question, non-blocking; ADR-022 specifies `domain_matches` for the pending cards, so the code stands.

## Change Intake (RUN-2026-12-04-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-04-PROJECT-CINTAKE): Increment 8: no acceptance test is superseded — PRD 008 C1 only adds examples and says the existing AT-010 and AT-035 tests are unchanged
- Change Intake (RUN-2026-12-04-PROJECT-CINTAKE): Increment 8: AT-044 stays, so the library dish names must reach the search without changing how find_recipe_urls is called (ADR-020 signature to be amended) — its inline stand-in takes four arguments, which is why T061 was parked, and the PRD does not say it changes
- Change Intake (RUN-2026-12-04-PROJECT-CINTAKE): Increment 8: a web title that can't be named shows the existing classification notice, and Find more still does not classify the library — C1 asks for the notice; Find more behaviour is not said to change

## Architecture Review (RUN-2026-12-04-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-04-PROJECT-ARCHREV): Build ADR-020 as designed except the finder signature: add RecipeUrlFinder.avoid_dishes beside an unchanged find_recipe_urls (ADR-023) — AT-044's stand-in takes only the four old parameters and is not superseded
- Architecture Review (RUN-2026-12-04-PROJECT-ARCHREV): A web title left out of a dish-name reply or given a bad value is matched by URL only, without the notice; only a failed request sets the flag — the PRD ties the notice to classification failing

## Decomposition (RUN-2026-12-04-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-04-PROJECT-DECOMP): Increment 8 is one milestone M9 with two tasks (T063 dish names and drop rule, T064 search request) — follows the PRD's single milestone; the search change is separable and small
- Decomposition (RUN-2026-12-04-PROJECT-DECOMP): PRD 008's additions to AT-010 and AT-035 go in new files as AT-055 and AT-056, with T061 and AT-051 numbers not reused — existing acceptance files must not change

## T063 Plan (RUN-2026-12-06-T063-PLAN)

- T063 (RUN-2026-12-06-T063-PLAN): No avoid_dishes or prompt change in T063; T063 only holds the library name set in the run — both belong to T064 and ADR-023, and nothing here may change the find_recipe_urls call (T061's conflict with AT-044)
- T063 (RUN-2026-12-06-T063-PLAN): name_dish returns DishNameResult and SuggestionService sets the plan flag via a repository method committed at once — the classification service has no plan id (ADR-023)
- T063 (RUN-2026-12-06-T063-PLAN): FakeClassifier gets a separate dishes_cut_off_above instead of widening cut_off_above — leaves every existing test's behaviour unchanged

## T063 Build (RUN-2026-12-06-T063-BUILD)

- T063 (RUN-2026-12-06-T063-BUILD): A failed web-title dish request calls PlanRepository.mark_classification_failed from SuggestionService._dish, committed at once — the classification service has no plan id and ingredients_failed must never be cleared

## T063 QA (RUN-2026-12-06-T063-QA)

- T063 (RUN-2026-12-06-T063-QA): Correctness-pass findings 1, 2, 3, 5, 6 and 7 are kept as built: they match ADR-020/ADR-023 and the plan's recorded decisions (left-out recipes re-requested; only imported names join the run set; one request per surviving page after the test scrape; no accent or punctuation folding; a left-out title gives no log). They are non-blocking spec questions, not Build rework — changing them needs an ADR amendment.

## T064 Plan (RUN-2026-12-06-T064-PLAN)

- T064 (RUN-2026-12-06-T064-PLAN): FinderMixin in base.py separate from ClassifierMixin; adapters inherit both — ADR-023 asks for a mixin with an empty default, and the classifier mixin is about classification
- T064 (RUN-2026-12-06-T064-PLAN): Service passes sorted(run.dish_names) to avoid_dishes in _ask — it is the set the drop rule uses, already includes this run's auto-imports, and is unique
- T064 (RUN-2026-12-06-T064-PLAN): Prompt dish block goes after the seen-pages block and before the reply line; blank names skipped — no-names prompt stays byte-identical and cleaning matches domains and URLs

## T064 QA (RUN-2026-12-06-T064-QA)

- T064 (RUN-2026-12-06-T064-QA): Unbounded dish-name list in the search prompt accepted for T064; cap left as a follow-up — plan Risks and ADR-023 specify the full sorted unique list, AT-056 asserts it, so a cap would need a spec change

## Change Intake (RUN-2026-12-08-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-08-PROJECT-CINTAKE): Increment 9 supersedes no acceptance test and has no conflicts or contract impact — the PRD's Changes to Existing Features section says None, and no acceptance test file refers to the browser setup or the stack file
- Change Intake (RUN-2026-12-08-PROJECT-CINTAKE): Keep the sandbox host list to the PRD's four, although uv python install would need another host — the PRD says nothing else is listed; recorded as a risk
- Change Intake (RUN-2026-12-08-PROJECT-CINTAKE): Increment 10 has no Behaviour Changes and no Contract Impact — the PRD states no user-facing behaviour changes and that every acceptance test keeps running unchanged, and no acceptance test refers to addopts or pyproject.toml.
- Change Intake (RUN-2026-12-08-PROJECT-CINTAKE): Read 'the same number of tests collected as before' as the effect of the ignore option alone — the new test the PRD asks for necessarily adds to the total.
- Change Intake (RUN-2026-12-08-PROJECT-CINTAKE): Leave tests/unit/test_packaging.py reading .env.example and record it as a risk — the PRD limits the change to pytest addopts, and whether the sandbox rule covers .env.example is not recorded in the project.

## Architecture Review (RUN-2026-12-08-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-08-PROJECT-ARCHREV): ADR-024: tests/browser/conftest.py overrides browser_type_launch_args to add --single-process and gives browser a dynamic scope, function when FACTORY_SANDBOX is 1 and session otherwise — keeps the unsandboxed shared browser exactly as today and lets stand-in tests exercise both branches
- Architecture Review (RUN-2026-12-08-PROJECT-ARCHREV): Stack gains only the sandbox domains; no permission rule for running pytest with FACTORY_SANDBOX set — the PRD asks for no more and leaves that proof to the first sandboxed run, so until then it is reported as not run
- Architecture Review (RUN-2026-12-08-PROJECT-ARCHREV): ADR-025 amends ADR-003: pytest addopts gains --ignore-glob=.env*, kept in pyproject.toml only — ADR-003 spells out the addopts string, so the change is recorded; no stack, standards or contract changes

## Decomposition (RUN-2026-12-08-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-08-PROJECT-DECOMP): Increment 9 is milestone M10 with one task, T065, as the PRD's single milestone says. AT-058 checks the stack hosts, which the Architecture Review already added, so T065 only turns it on — both features ship together.
- Decomposition (RUN-2026-12-08-PROJECT-DECOMP): AT-057 drives the ADR-024 fixtures through an inner pytest session in a subprocess, with a shared stand-in launch_browser in tests/fakes/fake_browser.py that records launches to a file — pytest-playwright refuses an in-process inner session (nested soft assertion scopes).
- Decomposition (RUN-2026-12-08-PROJECT-DECOMP): Increment 10 is one milestone (M11) with one task (T066). The PRD's unit test of pyproject.toml is registered as acceptance test AT-059 in tests/acceptance/test_f58_env_ignore.py, with no second copy under tests/unit — the project's convention is one acceptance test per PRD example; its other two examples are runs, so they are checks in T066.

## T065 Plan (RUN-2026-12-08-T065-PLAN)

- T065 (RUN-2026-12-08-T065-PLAN): In tests/acceptance/test_f57_sandbox_hosts.py, delete the import of pytest together with the skip marker — the marker is its only use, so ruff F401 would fail lint; no assertion changes
- T065 (RUN-2026-12-08-T065-PLAN): Add no tests beyond AT-057 and AT-058 — they cover both branches of both fixtures, and the read-at-call-time rule is checked by reading the conftest

## T065 QA (RUN-2026-12-08-T065-QA)

- T065 (RUN-2026-12-08-T065-QA): Keep --single-process appended without a browser_name check — PRD 009 puts other browsers out of scope and ADR-024 appends it whenever sandboxed; only Chromium is installed
- T065 (RUN-2026-12-08-T065-QA): Accept removing the import of pytest from test_f57_sandbox_hosts.py with its skip marker — recorded at Plan; the marker was its only use, ruff F401 would fail lint, and no assertion changed

## T066 Plan (RUN-2026-12-08-T066-PLAN)

- T066 (RUN-2026-12-08-T066-PLAN): Turning on AT-059 also removes the then-unused import pytest line (and its blank line) from tests/acceptance/test_f58_env_ignore.py, beyond deleting the skip marker — the marker is its only use, so ruff F401 would fail factory/validate lint; assertions and docstring stay unchanged

## Change Intake (RUN-2026-12-09-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): Increment 11 has no behaviour changes — the PRD's Changes to Existing Features section says None, so no acceptance test may be superseded
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): The guard on .github/ stands and image.yml should sit in its own task — project history shows agents could not write there, and the rest of the increment should not wait on it
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): The Proxmox update reads the port from the installed unit — the update command takes no port option and must not rewrite the unit or env file
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): Add mealie-manager.env to .gitignore — the Docker script's default env file would otherwise leave a secret key untracked but committable in the checkout
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): Register the PRD's script, workflow and README checks as acceptance tests from f59 on — they start processes, which the testing standard's unit level does not allow for, and increments 9 and 10 set the precedent
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): AT-060, AT-061 and AT-062 are the only tests listed under Behaviour Changes; AT-060 is retired with image.yml, AT-061 and AT-062 get replacement tests — the PRD names each of them. test_health.py::test_healthz_returns_ok and tests/integration/test_docker_deploy.py line 230 are not in the registry, so the design updates them as ordinary tests
- Change Intake (RUN-2026-12-09-PROJECT-CINTAKE): Keep the README Published image subsection mentioning sha- and latest, and keep the exact dirty-tree notice Deploying commit <sha>; uncommitted changes are not included. — AT-063 and the AT-062 dirty-tree test assert them and the PRD says they still pass or stay

## Architecture Review (RUN-2026-12-09-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-09-PROJECT-ARCHREV): ADR-026 records deployment: published GHCR image, Docker host script and native Proxmox LXC install, with the Dockerfile as the one source for the uv version and start command; ADR-001 and ADR-003 amended — no existing decision covered shipping beyond a hand build, and the app itself is unchanged.
- Architecture Review (RUN-2026-12-09-PROJECT-ARCHREV): The PRD script, workflow and README checks are acceptance tests from test_f59 on, run as subprocesses or file reads with a fake docker and dry runs; PyYAML parses image.yml; shellcheck-py is the only new dependency and factory/stack.toml is unchanged — the unit level is limited to fast pure code, and the PRD names no stack change.
- Architecture Review (RUN-2026-12-09-PROJECT-ARCHREV): Scripts run on bash 3.2, make the 64-character key with od from the system random source, and never pass it as an argument; a refused workflow write parks the task for the human — tests run on macOS and Linux, a tr and head pipeline fails under pipefail, and the guard is not to be worked around.
- Architecture Review (RUN-2026-12-09-PROJECT-ARCHREV): ADR-027: version from hatch-vcs tags, one get_version read once into app.state and a Jinja global, Overrides.app_version stub, scripts fall back to 0.0.0 without git, manual release.yml replaces image.yml; ADR-026 amended — keeps earlier acceptance tests working except AT-060 and AT-061 build line, which the PRD supersedes

## Decomposition (RUN-2026-12-09-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-09-PROJECT-DECOMP): Increment 11 is M12 (features 1 and 2) and M13 (features 3 and 4), as the PRD's Delivery Milestones say; M12 is T067 (Docker script, AT-061) then T068 (image workflow, AT-060), independent — the workflow goes second because the guard may refuse a write under .github and park it, which must not delay the script.
- Decomposition (RUN-2026-12-09-PROJECT-DECOMP): The deployment acceptance tests share one stand-in host, tests/fakes/fake_host.py, with its own integration test, and the executable bit of the scripts is a task criterion rather than an acceptance test — the editor tools cannot set it, so a test of it could stall the build.
- Decomposition (RUN-2026-12-09-PROJECT-DECOMP): Two milestones, M14 (version source: PRD features 1 and 2, change 1) and M15 (release: feature 3, changes 2 to 4, feature 4), as the PRD's Delivery Milestones say, unchanged; only M14 is planned now (T072, T073) — M15 tasks are set when M14 finishes.
- Decomposition (RUN-2026-12-09-PROJECT-DECOMP): AT-060 is superseded by AT-066 and AT-061 by AT-067 (both listed under Behaviour Changes in the increment 12 intake); AT-061 is superseded only for test_f60_dry_run_build_builds_this_checkout, the other tests in its file stay. AT-062 and AT-063 are not superseded: the new Proxmox version checks are a separate AT-068 and the README Releases checks are AT-069, since the existing substring checks keep passing.
- Decomposition (RUN-2026-12-09-PROJECT-DECOMP): Added a real_git option to tests/fakes/fake_host.py FakeHost (default off) so script tests can run against throwaway git repos with a known version, plus tests/acceptance/release_helpers.py for the repos — the PRD asks for tests with fixed known versions and the git stub cannot answer describe; existing tests are unchanged.

## T068 Plan (RUN-2026-12-09-T068-PLAN)

- T068 (RUN-2026-12-09-T068-PLAN): image.yml's build step sets context: . — build-push-action defaults to a Git context that ignores the checkout; this builds the same files as ci.yml
- T068 (RUN-2026-12-09-T068-PLAN): image.yml declares permissions once at workflow level with one job named publish — the PRD words them as the workflow's, and there is nothing to split
- T068 (RUN-2026-12-09-T068-PLAN): The GHCR login username is github.actor — the usual pairing with GITHUB_TOKEN, and no extra secret
- T068 (RUN-2026-12-09-T068-PLAN): image.yml sets no concurrency group, build cache or provenance option — neither the PRD nor ADR-026 asks, and the action defaults are enough

## T068 QA (RUN-2026-12-09-T068-QA)

- T068 (RUN-2026-12-09-T068-QA): Keep image.yml without a concurrency group in this task, although runs that finish out of order, or a re-run of an old main run, can leave latest on an older commit — the T068 plan decided it, re-running the newest run repairs it, and a group would cancel queued main runs and so skip their sha- tags; proposed as a follow-up
- T068 (RUN-2026-12-09-T068-QA): A version tag on a commit already built from main may overwrite its sha- tag with a new digest — PRD 011 F1 and ADR-026 require the sha- tag on both pushes and promise no immutability
- T068 (RUN-2026-12-09-T068-QA): Keep the v* trigger although a tag that is not a version publishes only the sha- tag and stays green — the PRD and AT-060 fix the trigger, tags are pushed by hand, and the plan lists this as an accepted risk

## T067 Plan (RUN-2026-12-09-T067-PLAN)

- T067 (RUN-2026-12-09-T067-PLAN): deploy.sh polls with curl only; a real run with a non-zero health timeout and no curl exits 1 before changing anything — one tool behaves the same on every host, and a missing one must not report a healthy app as failed
- T067 (RUN-2026-12-09-T067-PLAN): The health poll stops at whichever comes first, the counted 2-second sleeps or the elapsed seconds, reaching the timeout — it keeps the 60-second limit when a request hangs and lets a test with a stub sleep run without waiting
- T067 (RUN-2026-12-09-T067-PLAN): A dry run describes env file creation on a plain line without the plus prefix, prints the curl line only when the health timeout is above 0, and prints no success message — a file write is not a command, and nothing was started
- T067 (RUN-2026-12-09-T067-PLAN): A host-path volume is prepared before the pull and container removal, with sudo on both mkdir and chown when not root, and chown on every run — a sudo failure leaves the old container running, and paths such as /srv need sudo to create
- T067 (RUN-2026-12-09-T067-PLAN): An option value that is empty or starts with two hyphens counts as missing, and a MM_DEPLOY_HEALTH_TIMEOUT that is not a whole number exits 2 — stops --name --dry-run from doing a real run and avoids a bash arithmetic error
- T067 (RUN-2026-12-09-T067-PLAN): With --build any --image value is ignored; only a --volume starting with a slash is treated as a host path; the host in the success message is the output of hostname, else localhost — follows the PRD table, and hostname works with both BSD and GNU tools

## T067 QA (RUN-2026-12-09-T067-QA-REV3)

- T067 (RUN-2026-12-09-T067-QA-REV3): Keep the default env file at ./mealie-manager.env relative to the working directory, and create a new key whenever that file is missing, although a re-run from another directory replaces the container with a new key and leaves stored secrets unreadable — PRD 011 F2 fixes both the default and the rule that a missing env file is created; refusing a new key when the named container already exists is proposed as a follow-up needing a PRD change
- T067 (RUN-2026-12-09-T067-QA-REV3): A re-run without the first run's --volume, --port or --image recreates the container with the defaults — PRD 011 F2 defines a stateless script with these defaults; the README documentation in a later task should say to repeat the same options on upgrade
- T067 (RUN-2026-12-09-T067-QA-REV3): With --build any --image value is ignored without a warning — the T067 plan decision and PRD 011 F2 fix the built tag as mealie-manager:local; a warning on stderr is a possible follow-up

## Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM12)

- Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM12): M13 is T069 Proxmox script, T070 Docker deploy input checks, T071 README, in that order — T069 is riskiest and stays one task because AT-062 is one file; T071 last so it documents the final scripts
- Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM12): M13 task priorities are 10, 20, 30 in run order — the trace and merge history show the lowest number is taken first
- Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM12): Follow-ups: only the deploy.sh input checks become a task (T070); the image.yml concurrency group and tag edge cases are dropped as contrary to or defined by PRD 011, and refusing a new key waits for a PRD change

## T069 Plan (RUN-2026-12-09-T069-PLAN)

- T069 (RUN-2026-12-09-T069-PLAN): Option values that are empty or start with -- count as a missing value, and numeric options, --ip shape and --update combined with create options are usage errors (exit 2) — so --update --dry-run never runs for real and bad input fails before any machine check
- T069 (RUN-2026-12-09-T069-PLAN): --update on a stopped container exits 1 with a pct start hint, changing nothing; --gateway with --ip dhcp is ignored — pct exec fails on a stopped container and would show a misleading no-install message, and the PRD requires a gateway only for a static IP
- T069 (RUN-2026-12-09-T069-PLAN): Files are pushed with pct push --perms and installed in the container with install -D -m -o -g; the uv installer is downloaded to a file then run; the update dry run shows the port as a placeholder — pct push --group needs numeric ids, curl piped to sh hides a failed download, and a dry run reads nothing from the container

## T069 QA (RUN-2026-12-09-T069-QA)

- T069 (RUN-2026-12-09-T069-QA): Correctness pass gave 6 findings (2 important, 4 nit); passed to QA as carry-forwards to confirm or reject against the plan and PRD — plan chose Dockerfile read at create, update replaces tree except python/
- T069 (RUN-2026-12-09-T069-QA): Update does not rewrite the unit, env file or uv (spec question from correctness pass), and update's replace-in-place has no rollback — both are recorded plan decisions and AC10 says update writes neither env nor unit; not sent back, offered as a follow-up (re-render unit and re-install uv on update, stage-and-swap)

## T070 Plan (RUN-2026-12-09-T070-PLAN)

- T070 (RUN-2026-12-09-T070-PLAN): Port is normalised with 10# arithmetic and the normalised value is used everywhere — avoids octal reading of 0080 and keeps -p and the health URL equal
- T070 (RUN-2026-12-09-T070-PLAN): A dangling symlink or directory at the env path exits 1; the check also runs in a dry run, after the docker and curl PATH checks — it only reads, and writing through a dangling symlink would put the key somewhere the user did not choose
- T070 (RUN-2026-12-09-T070-PLAN): No automated test for the default time zone trim and no chmod 000 test — the script reads a fixed system path, and a runtime skip for root is allowed only for shellcheck; message wording is chosen here, tests assert key phrases only

## T070 QA (RUN-2026-12-09-T070-QA)

- T070 (RUN-2026-12-09-T070-QA): Volume validation stays limited to the slash rule in AC2; names like data:ro or with spaces are not checked in T070 — the AC and plan define only the slash case, so wider volume-name validation is a follow-up, not a Build rework.

## T071 Plan (RUN-2026-12-09-T071-PLAN)

- T071 (RUN-2026-12-09-T071-PLAN): Deploying section placed after the Bind mounts subsection, so it is the next ## after Running with Docker Compose as AT-063 requires — Bind mounts belongs to the Compose section
- T071 (RUN-2026-12-09-T071-PLAN): MM_DEPLOY_HEALTH_TIMEOUT is left out of the README — ADR-026 makes it a test hook of the Docker script, not a user option
- T071 (RUN-2026-12-09-T071-PLAN): Remove an unused import pytest from the F62 acceptance file if deleting the skip markers leaves it unused — lint must pass and it is the smallest change the marker removal forces

## T072 Plan (RUN-2026-12-09-T072-PLAN)

- T072 (RUN-2026-12-09-T072-PLAN): Put ARG APP_VERSION and the OCI LABEL after the tzdata RUN, just before the first COPY and uv sync — a changed version then leaves the apt layer cached, and ADR-027 only requires the ARG before the first uv sync
- T072 (RUN-2026-12-09-T072-PLAN): Add tool.uv cache-keys (pyproject.toml plus git commit and tags) so a uv sync after a new tag rebuilds the project and picks up the new version — without it uv reuses the cached editable build and the PRD's 'until the next uv sync' would not hold
- T072 (RUN-2026-12-09-T072-PLAN): Footer sits outside every Jinja block in base.html and is styled as body > footer (13px, --ink-muted, centred, same max-width and padding as main, narrower padding under 640px) — every page gets it and cannot drop it, and 13px matches the existing small-text size since tokens.css has no font-size tokens
- T072 (RUN-2026-12-09-T072-PLAN): Keep ADR-027's git_describe_command raw option; if the installed setuptools-scm rejects it outright (not just warns), use the same command under its newer scm.git.describe_command spelling and note it in build.md — same behaviour, and AT-064 checks only source and fallback_version
- T072 (RUN-2026-12-09-T072-PLAN): Add a unit test for get_version (installed value, and 0.0.0 when PackageNotFoundError is raised via monkeypatch) and a packaging test that the Dockerfile sets no persistent ENV SETUPTOOLS_SCM_PRETEND_VERSION — AT-064 covers neither the fallback branch nor the not-an-ENV rule

## T072 QA (RUN-2026-12-09-T072-QA)

- T072 (RUN-2026-12-09-T072-QA): docker-compose.yml build: . passes no APP_VERSION, so compose-built images report 0.0.0; accepted for T072 and left to M15 or a later spec change — ADR-027 lists only deploy.sh, create-lxc.sh and release.yml as version passers and accepts 0.0.0 for builds without APP_VERSION, and T072 scopes deploy scripts out (deploy.sh --build is AT-067)

## T073 Plan (RUN-2026-12-09-T073-PLAN)

- T073 (RUN-2026-12-09-T073-PLAN): describe excludes non-release tags with --exclude as well as --match — the glob also matches v1.2.3-rc1, which would change output when such a tag sits on HEAD
- T073 (RUN-2026-12-09-T073-PLAN): No commits exits 1 with 'No commits yet.' and missing git exits 1 with 'git is not installed.' — PRD is silent; a clear failure with empty stdout fits the stated error rules
- T073 (RUN-2026-12-09-T073-PLAN): When several release tags sit on HEAD, next names the highest in the already-released message — deterministic where the task is silent
- T073 (RUN-2026-12-09-T073-PLAN): Run mypy on deploy/release/version.py by hand and leave pyproject.toml files unchanged — the task allows this and pyproject is out of scope

## Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM14)

- Milestone Review (RUN-2026-12-09-PROJECT-REVIEWM14): M15 planned as T074 to T078, with the helper-hardening follow-up first because the scripts call the helper. The T072 compose follow-up is folded into T076. No follow-up dropped and no acceptance test added.

## T074 Plan (RUN-2026-12-09-T074-PLAN)

- T074 (RUN-2026-12-09-T074-PLAN): describe checks No commits yet first, then tag points-at HEAD (max release tag), then git describe; only a no-tag message gives the 0.0.0 fallback, other failures exit 1 with git's stderr — keeps existing messages and makes describe agree with next
- T074 (RUN-2026-12-09-T074-PLAN): Failure tests use a fake git script on PATH and a new optional path keyword on run_version, in a new tests/integration file — dubious ownership and describe failures cannot be reproduced reliably, and AT-065's file must stay unchanged

## T074 QA (RUN-2026-12-09-T074-QA)

- T074 (RUN-2026-12-09-T074-QA): Keep the plan's rule that any failure of git rev-parse --short=7 HEAD in describe reports No commits yet. — the plan fixes this wording and order (Decisions section); a narrower unborn-branch check is a possible follow-up, not a Build rework
- T074 (RUN-2026-12-09-T074-QA): Keep matching git's no-tag message on lower-cased stderr under LC_ALL=C — the plan chose this deliberately; unknown wording fails closed (exit 1), never a wrong version, so a git tag --merged probe is not needed

## T075 Plan (RUN-2026-12-09-T075-PLAN)

- T075 (RUN-2026-12-09-T075-PLAN): Remove import pytest from test_f65_release_workflow.py with the skip markers — it becomes unused and ruff F401 would fail lint
- T075 (RUN-2026-12-09-T075-PLAN): Pick the latest check run per name in shell after gh api --paginate --jq emits TSV, and treat a missing or null-conclusion run as failure — avoids --slurp support issues, works across pages, and the PRD requires an explicit success
- T075 (RUN-2026-12-09-T075-PLAN): Version step writes version and minor outputs and lists commits since the previous release tag in the summary; tag created with a bot git identity set in the step; push expressed as inputs.dry_run negation, never push: true — one version step feeds tags and build-arg, squash subjects carry PR numbers, annotated tags need a committer, and AT-066 searches for the push: true literal

## T075 QA (RUN-2026-12-09-T075-QA)

- T075 (RUN-2026-12-09-T075-QA): README line about publishing on every main push is left to T078; QA finding on README.md:70 recorded non-blocking — T075 scope lists the README as out of scope and T078 rewrites Published image

## T076 Plan (RUN-2026-12-09-T076-PLAN)

- T076 (RUN-2026-12-09-T076-PLAN): Version lookup sits inside the --build branch after repo_root — it is only used there, and without --build nothing may change
- T076 (RUN-2026-12-09-T076-PLAN): Lookup failure handled with || version empty, a 0.0.0 default and 2>/dev/null — one line covers non-zero exit, empty output and missing python3 without failing the script
- T076 (RUN-2026-12-09-T076-PLAN): Compose check is a plain-text test and the helper-failure test copies the script into a folder with no helper — avoids a YAML dependency and hiding python3 from PATH

## T076 QA (RUN-2026-12-09-T076-QA)

- T076 (RUN-2026-12-09-T076-QA): Carry-forward nits 1, 3 and 4 kept as designed, non-blocking: silent 0.0.0 fallback, compose APP_VERSION default 0.0.0 (documented in T078) and the plain-text compose test were all plan decisions — they match ADR-027 and the acceptance criteria

## T077 Plan (RUN-2026-12-09-T077-PLAN)

- T077 (RUN-2026-12-09-T077-PLAN): Compute the version inside report_tree, which already runs first on create and update and holds the sha — one place, one printed line
- T077 (RUN-2026-12-09-T077-PLAN): Show commit as unknown when git gives no sha, reusing the existing fallback — keeps the version line well formed for a copy with no history
- T077 (RUN-2026-12-09-T077-PLAN): Put SETUPTOOLS_SCM_PRETEND_VERSION right after UV_PYTHON_INSTALL_DIR in the env words of the uv sync line — beside them on one line, so AT-062 order checks hold

## T078 Plan (RUN-2026-12-10-T078-PLAN)

- T078 (RUN-2026-12-10-T078-PLAN): Remove the unused import pytest with the four skip markers — ruff would fail lint otherwise
- T078 (RUN-2026-12-10-T078-PLAN): Describe sha- tags as older images only in Published image — release.yml no longer makes them but AT-063 needs the word, and ADR-027 says older ones remain
- T078 (RUN-2026-12-10-T078-PLAN): Releases section says main only and needs validate and docker green — taken from release.yml; one section with no ### subsections to keep test splitting simple

## T078 QA (RUN-2026-12-10-T078-QA)

- T078 (RUN-2026-12-10-T078-QA): README keeps the phrase 'stale increment 11 image' because the plan's acceptance criteria require it; its staleness after v0.1.0 and the factory jargon are recorded as a non-blocking follow-up, not a Build rework — the criterion is a deliberate decision

## Change Intake (RUN-2026-12-24-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-24-PROJECT-CINTAKE): List AT-069 test_f68_published_image_says_only_releases_publish as affected by increment 13 — the PRD explicitly removes docker login ghcr.io and read:packages, which that test requires, so its claim that AT-069 passes unedited cannot hold for it
- Change Intake (RUN-2026-12-24-PROJECT-CINTAKE): Keep the four sandbox domains in stack.toml — AT-058 fixes the list and the PRD states no change to it; GitHub read access is granted outside the repository

## Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Increment 13 review stopped before design: the community-scripts/ProxmoxVE files could not be read (curl and git ls-remote denied by the permission mode; factory-fetch refuses the unpinned main URL). No ADR, stack or architecture.md changes were made, so shared function names and conventions are not designed from recollection.
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Architecture Review for increment 13 stopped before any ADR or architecture.md — the PRD requires the current community-scripts/ProxmoxVE files to be read before design. A curl of misc/build.func was denied by the permission mode, factory-fetch refused the main-branch URL because it is not an exact version, and the repository holds no copy. Designing from recollection would guess the shared function names, which the intake says not to do.
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Increment 13 Architecture Review stopped without architecture.md or ADRs: the PRD (New Features 1) requires reading the current community-scripts/ProxmoxVE repository before design, and this run could not read it (curl and git ls-remote not permitted, factory-fetch refuses an unversioned URL) — the shared function names and conventions are not to be guessed (intake, Risks).
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Stopped again before design, with no ADR, stack or architecture.md change: curl of misc/build.func is still denied by the permission mode and factory-fetch refuses a dated release tag as not an exact version. No mirror or look-alike URL was tried to get past either refusal. Unblock by placing the community files in the project or granting read access to raw.githubusercontent.com.
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Increment 13 review stopped before design again: the upstream copy (ProxmoxVE at e7135ac) does not hold the shared functions. Its ct scripts load core/build.func from a separate repository, community-scripts/core, which is not in the project. No ADR, stack, AGENTS.md, standards or architecture.md change was made, because the install-script override, the helpers the install and update steps call and the CI job environment all depend on that code. Unblock by adding a copy of community-scripts/core under factory/increments/13/upstream/core.
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): RUN-2026-12-24-PROJECT-ARCHREV: stopped before design again. factory/increments/13/upstream still holds only ProxmoxVE, whose scripts load core/build.func from community-scripts/core; that repository is not in the project. No ADR, stack, AGENTS.md, standards or architecture.md change was made. Unblock by adding community-scripts/core under factory/increments/13/upstream/core.
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): ADR-028: the installer points the shared scripts at this repository with COMMUNITY_SCRIPTS_URL, their own setting, in one marked block, not a function override — it covers both the install script download and the update command
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): ADR-028: the same marked block sets COMMUNITY_SCRIPTS_ALLOW_UNOFFICIAL=1, so the community unofficial-source warning is not shown — it is an extra opening question that defaults to Cancel, and the user pasted the command from this repository
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): Community convention differs from PRD 013: shared functions live in community-scripts/core, new scripts are submitted to community-scripts/DevScripts rather than ProxmoxVE, uv is installed by the shared setup_uv, and APP is Mealie-Manager so file names and hostname come out as mealie-manager — the community repository wins on convention
- Architecture Review (RUN-2026-12-24-PROJECT-ARCHREV): ADR-028: update moves the old program folder aside, copies the database, builds in a subshell and restores both on any failure; the CI job runs install and update in Debian 13 with a shim that fakes only the release download, against community-scripts/core main — no test hooks in the product scripts, and CI sees what users get

## Decomposition (RUN-2026-12-24-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): Increment 13 is one milestone, M16, of four tasks (T079 to T082), port change first — the PRD has no delivery milestones, its parts only make sense together, and the new unit start command is checked against the Dockerfile.
- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): AT-061 is already superseded, so its two port-8000 tests are replaced by tests in AT-070 and removed by T079; AT-067 is superseded by AT-070 — the change intake lists both and a test cannot be superseded twice.
- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): AT-061 superseded_by moved from AT-067 to AT-070, with its reason extended — the backlog check requires the replacement to be an active test, and AT-070 covers both the versioned build test and the port assertions.
- Decomposition (RUN-2026-12-24-PROJECT-DECOMP): Contract Impact in the increment 13 intake and architecture review reworded after increment-check refused the plan — the three Proxmox lines now name create-lxc.sh without its folder, which the check read as the test file; the AT-061 port line moved from the list to a note below it, because AT-061 was superseded in increment 12 and the check only counts supersessions made in this increment. The break is still authorised by PRD 013 and covered by AT-070.

## T079 Plan (RUN-2026-12-24-T079-PLAN)

- T079 (RUN-2026-12-24-T079-PLAN): README upgrade note is one physical line in the Docker host subsection, the only new line naming 8000 — PRD 013 asks for one line and the pending AT-074 test requires it on one line
- T079 (RUN-2026-12-24-T079-PLAN): Besides the listed removals, drop the import of stat from test_f60_docker_deploy.py and leave its other helpers and constants — only the removed test used stat, so ruff would fail
- T079 (RUN-2026-12-24-T079-PLAN): deploy.sh gets no check or fallback for older images that listen on 8000 — the PRD and ADR-028 allow the breaking change with no fallback; the gap until a new release is published is reported as a risk

## T079 QA (RUN-2026-12-24-T079-QA)

- T079 (RUN-2026-12-24-T079-QA): deploy.sh mapping to container port 6325 fails with images that listen on 8000 (v0.1.0, and latest until the next release): accepted, not sent back to Build — PRD 013 fixes the -p PORT:6325 line and allows no fallback, and the T079 plan decision names this exact case; publish a release before upgrading a host this way
- T079 (RUN-2026-12-24-T079-QA): The README upgrade note stays a single line in Docker host, with no separate note for Compose or docker run users — PRD 013 Compatibility asks for exactly that line in that section, and the pending AT-074 test allows 8000 on one README line only

## T080 Plan (RUN-2026-12-24-T080-PLAN)

- T080 (RUN-2026-12-24-T080-PLAN): T080's update_script prints 'Updating Mealie Manager is not supported yet. Nothing was changed.' with msg_error and exits 1 — a zero exit would let the shared exit trap run its update cleanup, which changes the container
- T080 (RUN-2026-12-24-T080-PLAN): The CI release shim calls the shared _forge_require_jq inside its _forge_release_json override — the function it replaces is what installs jq, which the shared deploy code needs straight after
- T080 (RUN-2026-12-24-T080-PLAN): The proxmox-install job builds its systemd image from debian:13 inside the test script, serves the commit under test as release v0.1.0 from a fixed folder inside the throwaway container, and runs the install with VERBOSE=yes — no third-party systemd image, and the no-key-in-output check then covers the output of every command

## T080 Build (RUN-2026-12-24-T080-BUILD)

- T080 (RUN-2026-12-24-T080-BUILD): Turning on AT-071 and AT-073 also removed the then unused import pytest from their two test files — ruff F401 fails lint otherwise; no assertion changed

## T080 QA (RUN-2026-12-24-T080-QA)

- T080 (RUN-2026-12-24-T080-QA): README keeps naming the deleted deploy/proxmox/create-lxc.sh until T082, not sent back to Build — the T080 task puts the README out of scope and T082 rewrites the Proxmox section; T082 must land before the next release or before the repository goes public

## T081 Plan (RUN-2026-12-24-T081-PLAN)

- T081 (RUN-2026-12-24-T081-PLAN): A successful update removes /root/.mealie-manager.pending itself — the shared cleanup cannot see a deploy made in the subshell, so the next update would redeploy and restart
- T081 (RUN-2026-12-24-T081-PLAN): Success is committed by renaming the previous folder to .discard before deleting it — an interrupted delete is then never restored as a broken program
- T081 (RUN-2026-12-24-T081-PLAN): A restore puts the database and version back first and moves the program folder back last — an interrupted restore is then repeated on the next run
- T081 (RUN-2026-12-24-T081-PLAN): The old version is kept in /root/.mealie-manager.previous during an update — recovery after an interruption can then name and record it
- T081 (RUN-2026-12-24-T081-PLAN): A failed database backup or folder move restarts the untouched service without restoring the partial backup — the PRD wants the app left running after a failed update
- T081 (RUN-2026-12-24-T081-PLAN): A release check that fails exits with its status, while up to date exits 0 — a failed check must not look like success
- T081 (RUN-2026-12-24-T081-PLAN): The restore runs systemctl reset-failed before starting the old version — a crash loop's start limit must not block it
- T081 (RUN-2026-12-24-T081-PLAN): CI serves releases as 999.0.x — the job then fails if the release shim is not used (T080 follow-up); the install script's journal output stays out of scope

## T081 Build (RUN-2026-12-24-T081-BUILD)

- T081 (RUN-2026-12-24-T081-BUILD): Removed the now unused pytest import from test_f71_proxmox_update.py together with its five skip markers - ruff F401 fails the lint check otherwise; no assertion changed

## T081 QA (RUN-2026-12-24-T081-QA)

- T081 (RUN-2026-12-24-T081-QA): An interrupted update is restored from the backup on the next run even if the new release has since been running and taking data, not sent back to Build — criterion 5 and ADR-028 step 2 require the restore; the exposure is an interruption during the 60 second health wait, and T082 or a follow-up should say that such data is lost
- T081 (RUN-2026-12-24-T081-QA): The container storage and resource checks may stop an unattended update before it restores an interrupted one, not sent back to Build — ADR-028 and the plan list the checks first; an interactive run can continue past them
- T081 (RUN-2026-12-24-T081-QA): A failed backup copy leaves no earlier backup, not sent back to Build — ADR-028 step 4 says delete any older backup and then copy, and the live database is left untouched

## T081 Build (RUN-2026-12-24-T081-BUILD-2)

- T081 (RUN-2026-12-24-T081-BUILD-2): The proxmox-install job puts a df in the test container that answers only the shared storage check (df / -P) with 10 percent used, and runs the update with var_cpu=1 and var_ram=1, instead of freeing runner disk as the plan's Risks suggested, so neither shared check depends on the runner and the product script has no test hook.

## T081 QA (RUN-2026-12-24-T081-QA-2)

- T081 (RUN-2026-12-24-T081-QA-2): Second QA round confirms two earlier spec resolutions, neither sent back to Build: an interrupted update is restored even over newer data, and the shared storage and resource checks run before that restore — criterion 5 and ADR-028 steps 1 and 2 require this order; a follow-up should keep a copy of the live database before the restore and warn about newer data

## T082 Plan (RUN-2026-12-24-T082-PLAN)

- T082 (RUN-2026-12-24-T082-PLAN): README warns that an interrupted update is restored by the next update, losing data entered since — matches update_script and was a follow-up for T082
- T082 (RUN-2026-12-24-T082-PLAN): README backup-by-copy says to stop the service first — copying a SQLite database in use can give an inconsistent file
- T082 (RUN-2026-12-24-T082-PLAN): Remove the unused pytest import along with the skip markers in the F73 and F74 tests — ruff would otherwise fail
- T082 (RUN-2026-12-24-T082-PLAN): README does not say the repository must be public with a release before the command works — one-time maintainer step that would go stale

## T082 QA (RUN-2026-12-24-T082-QA)

- T082 (RUN-2026-12-24-T082-QA): The stale README text in Backup (all state in /data), Releases (no tags yet) and Requirements (no Proxmox) is left as it is in T082 and listed as a follow-up, not sent back to Build — PRD 013 change 2 says everything else in the README stays, and plan criterion 10 allows no other section changes

## Change Intake (RUN-2026-12-28-PROJECT-CINTAKE)

- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Increment 14 supersedes no acceptance test — no existing test posts a preference or the reuse field, or asserts the whole search request; new examples go in new tests
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Preference points rank above ingredient reuse, not added to it — the PRD flags this as needing a choice and gives it as the assumed option; the run is hands-off
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Swap options stay in name order with no preference ticked; with preferences they order by points, then reuse, then name — the PRD says by reuse as today, but today they are listed by name
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): Meals counted from Mealie do not block a recipe when no_repeat_days is 0, and an absent reuse checkbox in a post means unticked — keeps the existing history-off setting and today's behaviour for posts without the field
- Change Intake (RUN-2026-12-28-PROJECT-CINTAKE): The plan description is sent only by POST and is never part of the GET form re-render — otherwise it would reach the server access log, which the PRD forbids

## Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV)

- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): ADR-029 recipe levels and preferences: preference points are a planner key above reuse; AI levels in a new recipe_ai_levels table from the same classification request; classify_recipes keeps its name and arguments and returns meals plus levels — the PRD ranks points strictly and existing request counts and stand-ins stay valid
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): ADR-030: preferences and meals reach the web search through a new finder method prefer, not new find_recipe_urls arguments — an active acceptance stand-in takes exactly the four parameters
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): ADR-031: third AI port PlanDescriber; the description box sits inside the plan form with hx-params excluding it, plus a hidden default submit button — a no-JavaScript post keeps edited values, the text never reaches a URL, and Enter still makes the plan
- Architecture Review (RUN-2026-12-28-PROJECT-ARCHREV): ADR-032: meals already in Mealie are extra planner input for reuse and no-repeat, stored with the plan; they are never slots, bought or scored — matches N4 and leaves plans unchanged when the box is unticked. No stack change

## Decomposition (RUN-2026-12-28-PROJECT-DECOMP)

- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): Increment 14 is two milestones, M17 (library preferences) and M18 (web, words, existing meals), as PRD 014 proposes, except that N2 chips on suggestion cards move to M18 — web previews only get levels with C4
- Decomposition (RUN-2026-12-28-PROJECT-DECOMP): Acceptance tests use the fake names fixed by the testing standard (calories, protein, levels, prefer, fake_describer) while skipped, and the delivering tasks add them to the fakes — the standard assigns that to the delivering task; a reset_nutrition_reread fixture was added to tests/conftest.py like the tag re-read one

## T083 Plan (RUN-2026-12-28-T083-PLAN)

- T083 (RUN-2026-12-28-T083-PLAN): Nutrition on ScrapePreview and on the fake ScrapeResult is left to M18; T083 reads it on RecipeDetail only — ADR-029 names both, but the task puts web previews out of scope and nothing would read it yet.
- T083 (RUN-2026-12-28-T083-PLAN): Suggestion placement keeps choosing on reuse only until suggestions have levels (M18), and the Mealie-over-AI merge is written in T085 — the task scope lists planner points and swap order only, and neither would have input before then.
- T083 (RUN-2026-12-28-T083-PLAN): The points bound caps each recipe by the most cooks its fitting slot dates allow (window and Mealie history), and takes the lower of a per-meal and a whole-plan total over unclaimed slots, in a new domain/pointsbound.py — admissible, cheap per node, and tight enough for reuse to prune.
- T083 (RUN-2026-12-28-T083-PLAN): A swap option's reuse score is the reuse of the plan's other cooked slots plus the candidate, with the library-wide weights the planner uses; leftover knock-on effects are ignored — ADR-029 asks for the reuse score with that recipe in the slot.
- T083 (RUN-2026-12-28-T083-PLAN): Posted preferences are de-duplicated into the fixed order and unknown values ignored; a disabled Lower cost box renders unticked — matches how meals are read, and the PRD gives no error for preferences.

## T083 Build (RUN-2026-12-28-T083-BUILD)

- T083 (RUN-2026-12-28-T083-BUILD): The new-plan phone layout browser test now expects 13 tap targets, not 10 — the three Preferences checkboxes add three, and each is still checked for the 44 px minimum

## T083 QA (RUN-2026-12-28-T083-QA)

- T083 (RUN-2026-12-28-T083-QA): Web suggestion placement staying reuse-only on a preference plan is accepted for T083 although ADR-029 has place take library points — the task plan and decision log defer it to M18 (PRD 014 C4), where suggestions get levels; the M18 task plan must include it
- T083 (RUN-2026-12-28-T083-QA): kJ figures and space or dot thousands separators giving wrong levels is left as is — ADR-029 fixes the first-number rule with the comma as the only thousands separator; changing it is a spec change, not a Build defect
- T083 (RUN-2026-12-28-T083-QA): Lower cost alone favouring cooked slots over leftovers before cost levels exist is accepted — the task notes say every recipe scores 1 until T085 and ADR-029 says a ticked preference favours cooked slots

## T084 Plan (RUN-2026-12-28-T084-PLAN)

- T084 (RUN-2026-12-28-T084-PLAN): Each ticked preference shows its summary figure even with no cooked slot, as 0 of 0, and the noun is always meals — the PRD gives one sentence form and AT-079 expects 1 of 1 meals
- T084 (RUN-2026-12-28-T084-PLAN): In N of M, N counts cooked slots at the wanted level, AI estimates included and unknown levels excluded; the figure carries no est. suffix — the PRD puts the suffix on chips only
- T084 (RUN-2026-12-28-T084-PLAN): Level chips use their own neutral style (sunk surface, line border, no dot) in the order calorie, protein, cost, and figures reuse the summary stat component after leftovers — the mockups predate them
- T084 (RUN-2026-12-28-T084-PLAN): Chips and figures are worked out from the recipe cache at each render and are not stored with the plan — ADR-010 keeps plan figures derived, so they follow every edit
- T084 (RUN-2026-12-28-T084-PLAN): FakeMealie ScrapeResult gains optional calories and protein in this task — the refresh-after-approve test needs an imported recipe with levels, and the testing standard already names the fields

## T084 Build (RUN-2026-12-28-T084-BUILD)

- T084 (RUN-2026-12-28-T084-BUILD): Remove the then-unused import pytest from tests/acceptance/test_f78_level_chips.py along with its skip markers — the markers were its only use, so ruff F401 would fail lint; no assertion changes

## T085 Plan (RUN-2026-12-28-T085-PLAN)

- T085 (RUN-2026-12-28-T085-PLAN): The classification tests that assert the old return type of classify_recipes or parse_recipe_labels get only their expected values and one override annotation rewrapped in RecipeLabels; every other earlier test, including all acceptance tests, stays unedited — ADR-029 changes the return type and mypy checks tests, so literally unedited is impossible; an equality shim would not satisfy the annotation
- T085 (RUN-2026-12-28-T085-PLAN): A level word counts only when it is exactly low, medium or high in lower case — the same strictness as meal names, and the task says not one of the three words is not known
- T085 (RUN-2026-12-28-T085-PLAN): AI levels are merged onto recipes in the planning and editing services from the classification result, not in LibraryService — that result is already empty without a provider with a model, so AI levels are never read then
- T085 (RUN-2026-12-28-T085-PLAN): A web suggestion's classification still uses only meals; its returned levels are discarded and not stored — web preview levels are M18
- T085 (RUN-2026-12-28-T085-PLAN): The live smoke test requires all three levels to be known for its one plain recipe — the task says the smoke tests expect levels in the reply

## T085 QA (RUN-2026-12-28-T085-QA)

- T085 (RUN-2026-12-28-T085-QA): Correctness finding that AI level words such as Low or high with a leading space are stored as not known and not asked again is left as is — plan criteria 3 and 4 and the T085 Plan decision require exact lower-case words and count an all-null row as done; accepting other casing is a spec change
- T085 (RUN-2026-12-28-T085-QA): Correctness finding that a failed levels backfill shows the notice saying recipes can fill any meal for now, while stored meal fit stays in force, is left as is — the PRD fixes that wording and ADR-029 keeps the stored meal fit; a different message is a spec change

## Milestone Review (RUN-2026-12-29-PROJECT-REVIEWM17)

- Milestone Review (RUN-2026-12-29-PROJECT-REVIEWM17): No contract test for nutrition in a test-scrape preview — Mealie v2.8.0 refuses to scrape local addresses (ADR-017), so CI cannot produce a preview; T088 proves the client with a unit test, keeps the AI fallback of ADR-030 and has the live smoke test report whether real previews carry nutrition. This replaces the ADR-030 line saying the contract test settles it
- Milestone Review (RUN-2026-12-29-PROJECT-REVIEWM17): M18 is seven tasks, T086 to T092, with two M17 follow-ups first — the steady browser waits go first because a passing commit was recorded as red after T085 and stalled the run for eight hours; web search and counted meals are each split in two to keep tasks near half a day; counted meals may take their own revision after 0014

## T086 Plan (RUN-2026-12-29-T086-PLAN)

- T086 (RUN-2026-12-29-T086-PLAN): One helper wait_for_plan(page) waits for the run overlay to be gone and then the plan grid to show, each with a 30 s timeout, and runs before any URL or find-more assertion that follows a run — a longer grid wait is no use if a 5 s wait in front of it fails first
- T086 (RUN-2026-12-29-T086-PLAN): The regenerate level test posts seed 7 and expects two High calorie chips and 0 of 2 meals low calorie — the planner ranks avoiding the old recipes above preference points, so the two high recipes must replace the two low ones and an unchanged plan fails
- T086 (RUN-2026-12-29-T086-PLAN): Browser waits for held-run step states and the 10 s release wait in test_run_flows stay as they are — the task scopes the longer timeout to the plan appearing after a run

## T086 QA (RUN-2026-12-29-T086-QA)

- T086 (RUN-2026-12-29-T086-QA): The 5 s run-step waits and the 10 s search release in test_run_flows stay unchanged; correctness-pass findings on them are non-blocking follow-ups — criterion 1 covers waits for the finished plan, and the plan already recorded that held-run waits are out of scope

## T088 Plan (RUN-2026-12-29-T088-PLAN)

- T088 (RUN-2026-12-29-T088-PLAN): The search prompt adds two lines after the ingredient list, only when there is something to say: 'The recipes are for these meals: lunch, dinner.' and 'Prefer recipes that are: high in protein, cheap to make.' - ADR-030 fixes the words but not the sentences, and empty values must leave the prompt unchanged for the earlier tests
- T088 (RUN-2026-12-29-T088-PLAN): Each stored suggestion keeps every known level (calorie, protein, cost) whatever is ticked; unknown measures are left out of the JSON - the PRD gives every preview levels, and T089 decides which chips show
- T088 (RUN-2026-12-29-T088-PLAN): The meals and preferences given to the finder come from the stored plan row, not from its slots - it is what the user ticked, and is the same for Make plan, Regenerate and Find more
- T088 (RUN-2026-12-29-T088-PLAN): The live Make plan smoke test reports preview nutrition by spying on MealieClient.test_scrape and raising a warning with the counts before it asserts, without failing when none carried it - a warning shows in the pytest summary without -s, and Mealie returning no nutrition is allowed by ADR-030

## T088 QA (RUN-2026-12-29-T088-QA)

- T088 (RUN-2026-12-29-T088-QA): A preview that gives energy in kilojoules is read as kcal and can be dropped by Lower calorie; left as is for T088 (spec question, non-blocking) — PRD 014 N1 and ADR-029 fix the first-number rule and ADR-030 drops on the resulting level; handling kJ is a spec change, worth a follow-up because the effect is now exclusion and not only ranking

## T089 Plan (RUN-2026-12-29-T089-PLAN)

- T089 (RUN-2026-12-29-T089-PLAN): Suggestion cards show level chips whatever their status (pending, approved, auto-imported or denied) — PRD 014 N2 says each suggestion card shows them and names no exception
- T089 (RUN-2026-12-29-T089-PLAN): In placement, a planned recipe missing from the library cache scores as levels not known, not 0 points — it matches how unknown levels score elsewhere and avoids offering a swap only because the recipe was deleted in Mealie
- T089 (RUN-2026-12-29-T089-PLAN): On import only the suggestion's AI-sourced levels are written, and no row when it has none; source_updated is the date_updated of the detail put in the cache after ingredient parsing — ADR-029 names AI levels only, and the row counts as current only if the dates match

## T089 Build (RUN-2026-12-29-T089-BUILD)

- T089 (RUN-2026-12-29-T089-BUILD): The T084 approve test in test_plan_insights counts slot chips only and asserts the card chip separately — suggestion cards now show chips too (plan criterion 2)
- T089 (RUN-2026-12-29-T089-BUILD): AT-081 set enabled = true in acceptance.toml although the plan leaves it to the factory — the Build stage rules require it and Build cannot advance without it

## T089 QA (RUN-2026-12-29-T089-QA)

- T089 (RUN-2026-12-29-T089-QA): Approving a card again after a failed read-back may replace levels that a later classification stored for that recipe; left as is for T089 (non-blocking) — ADR-029 and plan criterion 5 say the suggestion's AI levels are written on import, and it needs a failed read-back, a classification from another plan run and an unchanged date_updated; keeping a current row instead is a candidate follow-up

## T087 Plan (RUN-2026-12-29-T087-PLAN)

- T087 (RUN-2026-12-29-T087-PLAN): Planner candidates sort by (avoided, points per slot used, non-claiming first, reuse gain) instead of ADR-029 (avoided, points, gain), only when points can be earned — a cook that claims a leftover uses two slots, so raw points overrate it
- T087 (RUN-2026-12-29-T087-PLAN): The points bound allows for future leftover claims with a fractional per-slot relaxation in half points — admissible, cheap, and equal to the old bound when nothing can claim
- T087 (RUN-2026-12-29-T087-PLAN): PointsBound claim and unclaim take a slot index, and the one T083 unit test that passes a meal is updated — open leftover targets cannot be derived from a count per meal

## T087 Build (RUN-2026-12-29-T087-BUILD)

- T087 (RUN-2026-12-29-T087-BUILD): The bound unit test asserts 5 (not the Test Plan example 4) for four same-meal slots with only 2-point claimers — the Design rule gives one claim-free last slot plus three half slots, and the plan says to work expected numbers out from that rule; the bound is admissible, just not tight there

## T087 QA (RUN-2026-12-29-T087-QA)

- T087 (RUN-2026-12-29-T087-QA): Non-claiming recipes sorting ahead of claiming ones at equal points, 0 points included, is accepted where the leftover slot could be cooked anyway — the T087 scope and plan decision 1 ask for it, leftovers have no weight in the objective and ADR-029 expects fewer of them on preference plans; it does not cover leftover slots that no recipe can fill, which is a separate blocking issue

## T087 Build (RUN-2026-12-29-T087-BUILD-2)

- T087 (RUN-2026-12-29-T087-BUILD-2): A claiming cook is charged only the points its target slot could otherwise earn (at most its own), and sorts first when the target meal or the plan has fewer cooks left than open slots (QA issue 1) — fewest empties ranks above points (PRD 014 C2, ADR-029). Refines plan decision 1; plans with no preference are unchanged.

## T087 QA (RUN-2026-12-29-T087-QA-2)

- T087 (RUN-2026-12-29-T087-QA-2): The round 1 advice that a claiming cook comes first when the target meal is short is narrowed: it applies only when no later slot can still feed the same target at less cost in points, and shortage must count only cooks still possible under the no-repeat window — applied without those limits it loses points on three-meal plans and misses wasted lunches when the window is shorter than the plan

## T087 Build (RUN-2026-12-29-T087-BUILD-3)

- T087 (RUN-2026-12-29-T087-BUILD-3): A claiming cook sorts first only when the lunch or slot is at risk (cooks still possible under the no-repeat window are fewer than the open slots) and no later feeder of the same target can make the leftovers at a strictly lower cost in points, cost being the best cook of that slot minus its best claiming cook — applies the narrower rule of the QA round 2 log; plans with no preference are unchanged

## T087 QA (RUN-2026-12-29-T087-QA-3)

- T087 (RUN-2026-12-29-T087-QA-3): The whole-plan shortage check may put a claiming cook first only when leftovers in the target slot would leave fewer slots empty overall — a shortage in a meal whose slots neither the leftovers nor the freed cook can fill costs preference points and saves no slot

## T087 Build (RUN-2026-12-29-T087-BUILD-REV2)

- T087 (RUN-2026-12-29-T087-BUILD-REV2): A leftover claim goes first only if it leaves fewer slots empty overall (the largest cook shortage over any set of meals falls), replacing the two-part shortage check; trying both orderings was not used, as claim-first would still need this rule and the cheaper-later-feeder rule to avoid giving up points

## T090 Plan (RUN-2026-12-29-T090-PLAN)

- T090 (RUN-2026-12-29-T090-PLAN): The plan columns are added by revision 0015, not 0014 as ADR-032 says — T089 already used 0014 and the task asks for a new revision after it
- T090 (RUN-2026-12-29-T090-PLAN): The reuse_existing checkbox sits in its own fieldset after Preferences, with the legend Meals already in Mealie, so the tap-target test counts 14 — it is not a preference, and the mockup predates it
- T090 (RUN-2026-12-29-T090-PLAN): GET / with a start in the query ticks reuse_existing only when the query also carries reuse_existing=on — the form's own change request then keeps the user's choice
- T090 (RUN-2026-12-29-T090-PLAN): Counted meals are listed by date, then breakfast, lunch, dinner, then other entry types by name, and a recipe counted twice is named twice — the line is stable and matches the N count
- T090 (RUN-2026-12-29-T090-PLAN): PlanOutcome.reuse is the reuse score of counted and cooked recipes together — ADR-032 seeds the score with counted meals and the constant part does not change which plan wins

## T090 Build (RUN-2026-12-29-T090-BUILD)

- T090 (RUN-2026-12-29-T090-BUILD): T090 integration tests plan from 2026-12-29 so the counted 2026-12-29 entry is on a plan date — AT-083 posts a 1-day plan from 2026-12-28 and expects that entry counted, which ADR-032 rules out; T091 must resolve this before enabling AT-083

## T090 QA (RUN-2026-12-29-T090-QA)

- T090 (RUN-2026-12-29-T090-QA): Swap ignoring the counted meals until T091 is accepted for T090 — ADR-032 wants the date rule on swaps, but the T090 task puts it out of scope and T091 has it as an acceptance criterion; swaps behave as they did before T090
- T090 (RUN-2026-12-29-T090-QA): Shared chips, counts and the shared figure leaving out counted meals until T091 is accepted for T090 — the T090 task puts insights out of scope and T091 covers them; the figures stay correct for planned recipes

## T092 Plan (RUN-2026-12-29-T092-PLAN)

- T092 (RUN-2026-12-29-T092-PLAN): The plan list omits its plan-list element when there are no plans, and the one assertion at tests/integration/test_run_routes.py line 366 is inverted — AT-082 requires no plan-list after Fill in, and the template always renders it today, so both cannot hold
- T092 (RUN-2026-12-29-T092-PLAN): The plan form hx-trigger becomes change[target.name != 'description'], and the two assertions of the old value in tests/integration/test_plan_routes.py are updated — ADR-031 says the form trigger ignores the description box
- T092 (RUN-2026-12-29-T092-PLAN): Fill in sets hx-sync to closest form:replace — a field edit's re-render still in flight would otherwise replace the form and lose the filled-in reply
- T092 (RUN-2026-12-29-T092-PLAN): A blank description makes no AI request and re-renders the form with no status — the PRD is silent and an empty request would be billed for nothing
- T092 (RUN-2026-12-29-T092-PLAN): A meals list holding an unknown name applies the known meals and adds the left-out sentence, and a preference value that is not true or false is left out — PlanForm would drop unknown names silently but the user should be told
- T092 (RUN-2026-12-29-T092-PLAN): Line breaks in the description are normalised to one character before the 500-character cut, and a Make plan error page keeps the posted text in the box without storing it — matches the browser's maxlength count and keeps typed input
- T092 (RUN-2026-12-29-T092-PLAN): The describe smoke test goes in a new file tests/smoke/test_llm_describe.py — test_smoke_layout.py fixes the existing smoke file at three tests
- T092 (RUN-2026-12-29-T092-PLAN): SDK debug logging, which an operator can turn on with ANTHROPIC_LOG or OPENAI_LOG, is not suppressed for descriptions — it is off by default and the app itself never logs the text

## T092 QA (RUN-2026-12-29-T092-QA)

- T092 (RUN-2026-12-29-T092-QA): Keep the rule that an empty meals list from the AI is a failing value and adds the left-out sentence — the T092 plan says meals passes only with at least one known meal, the prompt already tells the AI to leave out what the description does not say, and no acceptance criterion is broken; a person may choose to treat an empty list as absent later

## T091 Plan (RUN-2026-12-29-T091-PLAN)

- T091 (RUN-2026-12-29-T091-PLAN): Swap options without plan preferences stay in name order; counted ingredients enter the reuse score only where options are already ranked by it — ADR-032 adds counted names to the score and does not add a new ordering
- T091 (RUN-2026-12-29-T091-PLAN): A stored counted meal whose recipe has left the library cache adds no ingredients to chips, ranking, placement or search, and still blocks its dates by recipe id — ingredients are not stored with the plan and Regenerate refreshes the list

## T091 Build (RUN-2026-12-29-T091-BUILD)

- T091 (RUN-2026-12-29-T091-BUILD): AT-083 is left skipped and disabled and the task is escalated, with the implementation committed — it plans one day from 2026-12-28 with the counted meal on 2026-12-29 (not a plan date under ADR-032), and line 178 asserts no plan-list element while /plans always renders it; Build may only remove skip markers
