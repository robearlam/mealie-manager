# Task Plan — T043: One-time tag re-read

Task: T043
Run: RUN-2026-12-02-T043-PLAN
Date: 2026-12-02

## Goal

Recipes cached by the previous release have no tags because the refresh re-reads only recipes whose
`dateUpdated` changed. The first plan generation after this release re-reads every recipe's detail
(tags and categories) once. The flag `app_settings.tags_reread_done` records a clean pass, and after
that the normal changed-only refresh applies again. A failed or partial pass never blocks the plan and
is tried again on the next plan (ADR-014; PRD N2).

## Acceptance Criteria

- AT-033 (`tests/acceptance/test_f32_tags_reread.py`, 3 tests) has its `@pytest.mark.skip` lines
  removed and nothing else changed, and passes.
- Migration `0008` adds `app_settings.tags_reread_done` (boolean, not null, server default false).
  A 0007 database upgrades with its settings row kept (single-row check constraint still enforced,
  existing values intact) and the flag false. `test_no_autogenerate_diff` passes, so a fresh database
  matches the models.
- `LibraryService.refresh(full_detail=True)` fetches detail for every listed recipe regardless of
  `date_updated`. With the default it behaves as today. After the call `detail_failed` says whether any
  per-recipe detail fetch failed.
- After the first plan (`create` or `regenerate`) with a clean read the flag is true. The next plan
  makes zero `GET /api/recipes/<slug>` requests for unchanged recipes.
- If a detail fetch fails during the full read: the plan is still produced (HTTP 200), the flag stays
  false, and the next plan reads every recipe's detail again. After a clean pass the flag is true and
  detail reads stop.
- An auth or unreachable error during the full read behaves as it does today (the plan fails with the
  existing message) and the flag stays false.
- `factory/validate all` passes.

PRD acceptance tests this task turns on: AT-033.

## Design

### Data model

`app_settings` gains one column:

| Column | Type | Rule |
|---|---|---|
| `tags_reread_done` | Boolean | not null, `server_default=false()` |

Migration `src/mealie_manager/db/migrations/versions/0008_tags_reread_flag.py`: revision `"0008"`,
`down_revision = "0007"`, docstring and style as 0007. `upgrade`:
`with op.batch_alter_table("app_settings") as batch: batch.add_column(sa.Column("tags_reread_done",
sa.Boolean(), server_default=sa.false(), nullable=False))`. `downgrade` drops it in batch mode. Batch
mode recreates the table, so the `ck_app_settings_single_row` constraint must survive (a test checks
it, as `test_0007_keeps_the_settings_row_constraints` does).

Model (`db/models.py`, `AppSettings`):
`tags_reread_done: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=false())`
(`Boolean` and `false` are already imported).

### Service surface

- `SettingsRepository.mark_tags_reread_done() -> None`: `update(AppSettings).where(id == SETTINGS_ID)
  .values(tags_reread_done=True)`. No other write path.
- `LibraryService.refresh(full_detail: bool = False) -> tuple[Recipe, ...]`; new public attribute
  `detail_failed: bool`, reset to false at the start of every refresh.
- UI, routes, and Mealie client: no change. No new messages.

## Approach

`services/library.py`:
- `__init__`: `self.detail_failed = False`.
- `refresh(full_detail=False)`: reset `self.detail_failed = False` next to `self.problems = ()`.
  Build `changed` as `list(summaries)` when `full_detail`, else the current changed-only filter (pull
  the filter into a small private `_changed(summaries, cached)` helper to keep `refresh` short).
  In the loop, a `MealieApiError` result sets `detail_failed = True` (a local flag copied to the
  attribute before the commit) alongside the existing `problems` entry and `continue`; the old cache
  row stays. `MealieAuthError` and unreachable errors still propagate out of `pool.map`, so nothing
  commits and the attribute stays false; the caller never reaches the flag code.
- The upsert already stores `detail.tags`, which `_tag_names` builds from `tags` plus
  `recipeCategory`, so a full read refreshes both.

`services/planning.py`:
- New `PlanService._refresh_library() -> tuple[Recipe, ...]`:
  ```
  done = self._settings.get().tags_reread_done
  recipes = self._library.refresh(full_detail=not done)
  if not done and not self._library.detail_failed:
      self._settings.mark_tags_reread_done()
      self._session.commit()
  return recipes
  ```
  `create` and `regenerate` call it in place of `self._library.refresh()`. Nothing else in `src/`
  calls `refresh` (checked: only these two sites).
- Classification then runs on the refreshed cache as before. A recipe whose tags changed from empty
  to tagged is picked up by the existing classification and meal-fit path with no further change.

`db/models.py`, `db/repositories.py`, migration as in Design.

Files touched: `src/mealie_manager/db/migrations/versions/0008_tags_reread_flag.py` (new),
`db/models.py`, `db/repositories.py`, `services/library.py`, `services/planning.py`,
`tests/conftest.py`, `tests/acceptance/test_f32_tags_reread.py` (marker removal only),
`tests/integration/test_migrations.py`, `tests/integration/test_library_service.py`,
`tests/integration/test_plan_routes.py` or a new `tests/integration/test_tags_reread.py`.

## Slices

1. Migration `0008`, `AppSettings.tags_reread_done`, `SettingsRepository.mark_tags_reread_done`.
   Update `tests/integration/test_migrations.py`: add `tags_reread_done` to `EXPECTED["app_settings"]`;
   the two `version_num == "0007"` assertions become `"0008"`; add a 0007-to-0008 test and the
   default and constraint checks.
2. `LibraryService.refresh(full_detail)` and `detail_failed`, with unit-level integration tests in
   `tests/integration/test_library_service.py`.
3. `PlanService._refresh_library()` used by `create` and `regenerate`; service-level tests.
4. `reset_tags_reread` fixture in `tests/conftest.py`; remove the three `skip` markers from
   `test_f32_tags_reread.py`.
5. `factory/validate all`; fix lint, types and any existing test that counts detail GETs across a
   first plan (see Risks).

## Test Plan

| Criterion | Test |
|---|---|
| Migration, defaults, constraint, no diff | `test_migrations.py`: `test_upgrade_creates_expected_tables_and_columns` (EXPECTED updated), `test_app_settings_single_row_with_defaults` (flag is 0/false), new `test_0008_adds_the_flag_false_and_keeps_settings` (upgrade a DB at 0007 with a non-default `no_repeat_days`, check value kept, flag false, second row insert still raises `IntegrityError`), `test_no_autogenerate_diff` |
| Full detail ignores `date_updated` | `test_library_service.py`: refresh twice (second fetches none, existing test), then `refresh(full_detail=True)` fetches one GET per recipe and stores new tags/categories from a changed `FakeMealie` recipe without a `dateUpdated` change |
| Default refresh unchanged | existing `test_second_refresh_fetches_no_detail` stays green |
| `detail_failed` | `fail_detail_on("stew")` then `refresh(full_detail=True)`: flag true, `problems` names it, old row kept, others updated; clean refresh resets it to false; `refresh()` default with a failure also reports true |
| Auth failure | `fail_detail_on(slug, status=401)` still raises `MealieAuthError` with `full_detail=True` |
| Flag after first plan; none on second | AT-033 test 2, plus an integration test that reads `AppSettings.tags_reread_done` before and after `create`, and after `regenerate` |
| Failure never blocks plan, retried | AT-033 test 3, plus an integration test that the flag stays false after a failed read and the plan exists |
| First plan honours tags with no edit | AT-033 test 1 |
| Fresh install | integration: empty cache, first `create` sets the flag |

`reset_tags_reread` (in `tests/conftest.py`): depends on `app`; returns a callable that opens
`app.state.session_factory()`, runs `update(AppSettings).values(tags_reread_done=False)` and
`update(RecipeCache).values(tags=[])`, and commits. The saved copy has no separate categories column
(categories merge into `tags`), so one reset covers both.

## Risks

- Existing tests that count detail GETs on a first plan: the flag defaults false, so a first plan now
  reads every recipe's detail even for a cached library. A fresh app and an empty cache read every
  recipe anyway, so most counts hold; tests that pre-populate the cache through the library service
  and then call `PlanService.create` may count differently. Fix the count in the test, not the code,
  only when the old number was the changed-only figure for a cache that had been filled directly.
- Batch-mode table recreate on `app_settings` could drop the single-row check or server defaults; the
  migration test covers both and the autogenerate diff catches a drifted default.
- Concurrency: two plans generated at once both read fully and both set the flag; harmless.
- The failed-read plan uses the stale tags of the one failed recipe until the retry; accepted by
  ADR-014 ("never blocks the plan").

## Decisions

- Only a failed per-recipe detail fetch counts as a failed re-read; list-page skips do not. Auth and
  unreachable errors still fail the whole refresh, leaving the flag false.
- `detail_failed` is a public attribute on `LibraryService` beside `problems`, so `refresh` keeps its
  return type and no caller changes.
- One `PlanService._refresh_library()` helper serves `create` and `regenerate`; it sets the flag
  through `SettingsRepository.mark_tags_reread_done()` and commits immediately.
- `reset_tags_reread` returns a callable (the acceptance tests call it mid-test) and empties `tags`
  only, since categories are merged into `tags`.
- A recipe whose detail fails in the full read keeps its old cache row.

All five are recorded in `factory/decisions.md`.
