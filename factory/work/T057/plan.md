# Task Plan — T057: Resumable imports

Task: T057
Run: RUN-2026-12-03-T057-PLAN
Date: 2026-12-03
Base commit: fd90efc

## Goal

Once Mealie returns the slug for an imported suggestion, the import counts as done. The slug is
stored with the suggestion, so a failed read-back is never reported as a failed import. The card
then says "Imported <title>, but couldn't read it back from Mealie: <error>. Approve again to
finish". Approving again only reads the recipe back and places it, and never imports a second copy.
Allow-listed auto-imports whose read-back fails are kept in the review queue instead of being
deleted (PRD 006 C8, ADR-018).

## Acceptance Criteria

1. AT-048 (`tests/acceptance/test_f47_import_readback.py`, all three tests) is enabled and passes,
   and `factory/backlog/acceptance.toml` sets AT-048 to `enabled = true`. Only the skip markers go
   (and `import pytest` if it is then unused). No assertion changes.
2. Revision `0010` (down revision `0009`) adds nullable `suggestions.imported_slug` (string) and
   `suggestions.readback_error` (string). Existing rows keep their values and get `NULL` in both
   columns. The ORM model matches, so the autogenerate diff is empty.
3. Approve and auto-import both go through one two-step path in `services/suggestion.py`:
   - With no stored slug, `create_from_url` is called. If it fails, behaviour is as today: "Could
     not import <title>: <error>" in `suggestion-status`, the row stays pending with no slug and no
     recipe id, an auto-import is deleted and logged, and nothing is placed.
   - If it succeeds, the slug is stored and committed before any other call.
   - Then `get_recipe(slug)`. A `MealieError` stores its `user_message` in `readback_error`,
     commits, and leaves the status `pending` with `mealie_recipe_id` NULL.
   - With a stored slug, Approve never calls `create_from_url`. It only reads back and places.
     On success the row becomes `approved` (also for a former auto-import), stores
     `mealie_recipe_id`, clears `readback_error`, caches the recipe, and applies the usual
     placement rules and messages (placed, "has changed", no-repeat, unplaced, not placed).
4. After a failed read-back, the Approve response and the plan page show the message
   `Imported <title>, but couldn't read it back from Mealie: <error>. Approve again to finish` once,
   inside that suggestion's card, in an element with `role="status"` and
   `data-testid="suggestion-readback"`. It is not shown in `suggestion-status`, and "Could not
   import" does not appear. The card keeps `data-status="pending"` and both **Approve and import**
   and **Deny**. Once the read-back succeeds, no card has `suggestion-readback`.
5. A failed read-back that happens again stores the latest error and still makes no second import.
6. Deny on a pending suggestion with a stored slug answers "Already imported, so it can't be
   denied" in `suggestion-status`. It changes nothing: no denied URL, no status change, no Mealie
   request, and the card message stays.
7. An allow-listed auto-import whose read-back fails is kept as `pending` with its slug and error.
   It counts towards the run's stored total, claims its target slot (later URLs in the run and
   later **Find more** runs don't target it), and adds no run note or discovery status text. It
   does not count as auto-imported. The plan's slots are not reloaded for it.
8. **Find more** with such a suggestion keeps it unchanged (same slug, error and target), never
   calls `create_from_url` for its URL, and does not target its slot.
9. **Regenerate** deletes such a suggestion as today, slug included, and makes no
   `create_from_url` call for it. Mealie still holds exactly one copy of the recipe.
10. The migration test covers `0010`.
11. On the plan page at 1280 px and 390 px wide, a card in the read-back state keeps the existing
    card layout (site, title, url, placement, ingredients, figures, actions). The message sits
    between the figures line and the action buttons, has no horizontal overflow even with a long
    error such as an unreachable URL, and the action buttons stay at least 44 px high on phones.
    Other cards are unchanged from the mockup `factory/design/screens/web-suggestions.png`.
12. `factory/validate all` passes.

PRD acceptance tests turned on: **AT-048**.

## Design

### Data model

Revision `src/mealie_manager/db/migrations/versions/0010_suggestion_import_slug.py`:

```python
revision = "0010"
down_revision = "0009"

def upgrade() -> None:
    with op.batch_alter_table("suggestions") as batch:
        batch.add_column(sa.Column("imported_slug", sa.String(), nullable=True))
        batch.add_column(sa.Column("readback_error", sa.String(), nullable=True))

def downgrade() -> None:
    with op.batch_alter_table("suggestions") as batch:
        batch.drop_column("readback_error")
        batch.drop_column("imported_slug")
```

`db/models.py` `Suggestion` gains:

```python
imported_slug: Mapped[str | None] = mapped_column(String, nullable=True)
readback_error: Mapped[str | None] = mapped_column(String, nullable=True)
```

`readback_error` holds only a `MealieError.user_message` (app-made text, never LLM text or a
secret). No new status value.

### UI (`web/templates/partials/plan_grid.html`, `web/static/app.css`)

Inside the suggestion `<li class="card">`, after the `card-figures` paragraph and before
`card-actions`:

```jinja
{% if item.readback_text %}<p class="card-readback" role="status" data-testid="suggestion-readback">{{ item.readback_text }}</p>{% endif %}
```

- The text comes from the service (`SuggestionView.readback_text`), not template logic. Autoescape
  stays on.
- `app.css`: `.card-readback { margin: 0; overflow-wrap: anywhere; }`. The neutral
  `[role="status"]` look (`--surface-sunk`, `--ink`, `--radius-sm`, token spacing) is kept. Not
  saffron (that is for shared ingredients only) and not danger (the import worked). The rule uses
  token variables only.
- Nothing else in the card changes. The pending branch already renders both forms.
- New `data-testid`: `suggestion-readback` (already listed in the design standard, increment 6).

### HTTP routes

No new routes or form fields. `POST /suggestions/{id}/approve` and `/deny` render
`suggestion_status=result.status_text` (see Approach). For a read-back failure this is `None`.

### Integration contracts

No new `MealieClient` method. The existing `create_from_url` and `get_recipe` are used. No contract
test change.

## Approach

All behaviour lives in `src/mealie_manager/services/suggestion.py` (ADR-018 names it as the one
path).

1. **Messages** (`src/mealie_manager/messages.py`): add
   `SUGGESTION_READBACK_FAILED = "Imported {title}, but couldn't read it back from Mealie: {error}. Approve again to finish"`.
2. **Repository** (`db/repositories.py`, `SuggestionRepository`), using ORM-enabled
   `session.execute(update(Suggestion)...)` like `set_status`. This keeps identity-map objects in
   sync, which matters because the session uses `expire_on_commit=False`.
   - `record_import(suggestion_id, slug)` sets `imported_slug`.
   - `record_readback_error(suggestion_id, error)` sets `readback_error`.
   - `finish_import(suggestion_id, status, mealie_recipe_id)` sets status and recipe id, and sets
     `readback_error` to NULL.
   - `set_status` is unchanged (Deny uses it).
3. **Review result**: add `ReviewOutcome.READBACK_FAILED = "readback_failed"`, and a property
   `ReviewResult.status_text -> str | None` that returns `None` for `READBACK_FAILED` and `message`
   otherwise. `message` stays `str` (it holds the card text), so existing callers and tests keep
   their types.
4. **`_import_and_apply(row, status)`** becomes three steps, split into small helpers to stay under
   about 40 lines:
   - `_ensure_imported(row) -> str | ReviewResult`: returns `row.imported_slug` if it is set.
     Otherwise it calls `create_from_url`. A `MealieError` gives today's `FAILED` result. On
     success it calls `record_import` and commits, then returns the slug. Copy `row.title` and
     `row.plan_id` into locals first.
   - `_read_back(row, slug) -> RecipeDetail | ReviewResult`: calls `get_recipe(slug)`. A
     `MealieError` calls `record_readback_error(row.id, exc.user_message)`, commits, and returns
     `ReviewResult(plan_id, READBACK_FAILED, SUGGESTION_READBACK_FAILED.format(...))`.
   - On success: `library.add(detail)`, `finish_import(row.id, status, detail.id)`, commit, then
     `_apply` as today. The return type is still `tuple[ReviewResult, str | None]`.
   - `approve` passes `"approved"`. A pending row with a slug goes through the same path and skips
     the import.
5. **`deny`**: after the `approved/auto_imported` and `denied` checks, if `row.imported_slug` is
   set, return `UNCHANGED` with `SUGGESTION_DENY_AFTER_IMPORT` and touch nothing.
6. **`_auto_import`**: match on the outcome.
   - `FAILED`: delete and log, as today.
   - `READBACK_FAILED`: `run.stored += 1`, then `run.extend(names, row_title, key)` (claim plus
     virtual placement, the same as a pending suggestion). No note. Log a warning with the URL and
     the error text (no key).
   - Otherwise: as today (stored, note when unplaced, `reload` when placed).

   Capture the title before `_import_and_apply`, because `_auto_import` reads the row first.
7. **View** (`services/planning.py`): `SuggestionView.readback_text: str = ""`. In
   `_suggestion_views`, set it to `SUGGESTION_READBACK_FAILED.format(title=row.title,
   error=row.readback_error)` when `row.status == "pending"` and `row.readback_error` is set.
8. **Routes** (`web/routes/pages.py`): approve and deny pass `suggestion_status=result.status_text`.
9. **Template and CSS**: as in Design.
10. **FakeMealie** (`tests/fakes/fake_mealie.py`): add `fail_import_on(url, status=500)`, which
    makes `create_from_url` for that URL answer `status` (like `fail_detail_on`). Existing tests
    that used `fail_detail_on` to make an auto-import fail now mean "the import request failed",
    and switch to it. A recipe-read time-out helper is not added: AT-048 wraps the transport
    itself, and `fail_detail_on` covers the integration tests.

Find more and Regenerate need no code change. `_start` already claims every pending row's target
and puts every stored URL in `seen`. `PlanService.regenerate` already calls
`delete_for_plan`. Tests pin both.

Layering holds: `domain/` does not change, the handlers stay one service call plus render, and SQL
stays in the repository. No new dependency.

## Slices

1. **Schema**: revision `0010`, the model columns, and the `test_migrations.py` update (EXPECTED
   columns, `0009` version asserts become `0010`, and a new `test_0010_...`).
2. **Service and repository**: messages, repository methods, `ReviewOutcome`/`status_text`, the
   two-step `_import_and_apply`, `deny`, `_auto_import`. Add `FakeMealie.fail_import_on`. Update
   the existing service tests whose meaning changed, and add the new service tests.
3. **View, route, template, CSS**: `readback_text`, `status_text` in the two routes, the card
   element, and `.card-readback`. Add the route tests. Remove the AT-048 skip markers and set
   `enabled = true` in `acceptance.toml`.
4. **Browser**: a new test in `tests/browser/test_suggestions.py` for the read-back card at 1280
   and 390 px (screenshots, no horizontal scroll, buttons at least 44 px on the phone), then finish
   it with Approve. Compare against the mockup. Run `factory/validate all`.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 3, 4, 6 | AT-048 (three tests): remove only the skip markers |
| 2, 10 | `tests/integration/test_migrations.py`: `EXPECTED["suggestions"]` gains both columns; version asserts read `0010`; new `test_0010_keeps_suggestions_and_adds_empty_columns` upgrades to `0009`, inserts a plan and a suggestion, runs migrations, asserts the row is kept with `imported_slug` and `readback_error` NULL. `test_no_autogenerate_diff` stays green |
| 3 (failed import as today) | existing `test_import_refused_by_mealie…`, `…blocked_as_local…`, `…rejected_key…` stay green; `_assert_still_pending` also asserts `imported_slug is None` and `readback_error is None`; existing route test `test_failed_import_shows_the_error_and_stays_pending` unchanged |
| 3, 4 (service) | replace `test_failed_detail_read_after_import_leaves_the_suggestion_pending` with `test_failed_read_back_stores_the_slug_and_keeps_the_suggestion_pending`: `fail_detail_on("chicken-rice-bowl")` → outcome `readback_failed`, `status_text is None`, message equals the full text, row `pending` with `imported_slug == "chicken-rice-bowl"`, `readback_error` set, `mealie_recipe_id` None, slot empty, one `create/url` request |
| 5 | new `test_repeated_failed_read_back_never_imports_again`: approve twice while failing (the second error differs, e.g. 500 then 401 status via `fail_detail_on(slug, status=...)`) → still one create, `readback_error` holds the latest; `allow_detail_on` then approve → `approved`, recipe id stored, `readback_error` None, slot filled, still one create |
| 3 (changed slot) | new `test_second_approve_after_a_changed_slot_reports_it`: fail the read-back, change the target slot to another recipe, allow, approve → "has changed" message, status `approved`, slot untouched, one create |
| 6 | new service test `test_deny_after_a_failed_read_back_is_refused`: message, status `pending`, URL not denied, no new Mealie request |
| 7 | rewrite `test_allow_listed_import_failure_drops_the_url_and_continues` to use `fail_import_on(URL)` (behaviour unchanged). New `test_allow_listed_read_back_failure_is_kept_pending_and_claims_its_slot`: allow-listed URL with `fail_detail_on`, unlisted URL2, two empty dinner days → row 1 pending with a slug, `result.stored == 2`, `result.status is None`, row 2's `target_slot_id != ` row 1's. Switch `test_later_searches_exclude_every_url_seen…` and the lock-order test (`fail_detail_on("two")`) to `fail_import_on` so their counts keep their meaning |
| 8 | new service test `test_find_more_keeps_an_unread_import_claimed`: after a failed read-back, discover again with URL2 → row 1 unchanged, URL2 not targeted at row 1's slot, creates still 1. Route test `test_find_more_keeps_the_read_back_message` (POST `/plans/{id}/suggestions/find`): card still has `suggestion-readback` |
| 9 | route test `test_regenerate_drops_an_unread_import`: failed read-back, then `POST /plans/{id}/regenerate` (no HX) → no suggestion rows for the plan, no `suggestion-readback`, `create/url` count unchanged, exactly one Mealie recipe with that `org_url` |
| 4 (route) | route test `test_read_back_failure_shows_on_the_card_only`: the `suggestion-readback` element is inside `suggestion-<id>`, has `role="status"`, no `suggestion-status`, `approve-<id>` and `deny-<id>` present; repeat with `HX-Request` (partial) |
| 11 | browser `test_read_back_card_fits_and_finishes` in `tests/browser/test_suggestions.py`; manual comparison with `web-suggestions.png` in Build and QA |
| 12 | `factory/validate all` |

No new route, so the unauthenticated-redirect tests already in `test_suggestion_routes.py` still
cover approve, deny and find.

## Risks

- **Stale ORM rows.** The session uses `expire_on_commit=False`. Use ORM-enabled `update()`
  through `session.execute`, which synchronises loaded objects, as `set_status` already does.
  Otherwise the page rendered in the same request could miss the new slug or error. The route tests
  catch this.
- **Tests whose meaning changed.** Several existing tests used `fail_detail_on` to mean "the import
  failed". Left alone, their counts change (a kept suggestion now counts). Switch them to
  `fail_import_on` and don't loosen their assertions.
- **`_run.extend` fake ids** use `web:<stored>`. Increment `stored` before `extend`, as the pending
  path does, so the fake ids stay unique.
- **Recipe deleted in Mealie** before the read-back succeeds: the suggestion never finishes and
  stays until Regenerate (ADR-018 consequence; out of scope).
- **T058 adds revision `0011`** on top of `0010`. Keep the revision id exactly `"0010"`.

## Decisions

- Read-back failure is a new `ReviewOutcome.READBACK_FAILED` with a `status_text` property that
  returns `None`. The route renders `status_text`, so the message goes only on the card, the
  handler stays one call, and `message` stays `str` for existing callers.
- `readback_error` stores only the error's `user_message`. The card sentence is built when the view
  is rendered from `SUGGESTION_READBACK_FAILED`, so the title and wording live in one place.
- The card message is a neutral `role="status"` paragraph placed between the figures and the
  actions, with `overflow-wrap: anywhere`. The mockup has no such state, saffron and danger have
  other meanings, and errors can contain long URLs.
- `FakeMealie` gains `fail_import_on(url)` and no read time-out helper. AT-048 times out through
  its own transport, and existing "import failed" tests need a true import-request failure now
  that a read-back failure keeps the suggestion.
- A successful second Approve of a former auto-import sets `approved`. The intake for increment 6
  says so, and AT-048 asserts it.
- An auto-import whose read-back fails is logged at warning level with its URL and error text. This
  matches the existing dropped-import log and holds no secret.
