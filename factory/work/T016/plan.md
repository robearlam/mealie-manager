# T016 Plan: Suggestion storage and placement

Run: RUN-2026-11-30-T016-PLAN. Task: `factory/backlog/tasks/T016-suggestion-storage-and-placement.md` (Epic E6, Milestone M2, depends on T010).

## Goal

Give web suggestions a home in the database and a pure rule for where they would go. This adds the `suggestions` and `denied_urls` tables (Alembic revision `0004`), repository functions over them, and `domain/suggestions.py::place`, which decides whether a suggestion would `fill` an empty slot, `swap` a cooked slot, or do `none` (PRD F06, ADR-004, ADR-007 step 7). Nothing calls the LLM, scrapes, renders the queue or approves and denies here. Those are T017 and T018.

## Acceptance Criteria

1. `domain/suggestions.py::place` is pure. It imports only the standard library and other `domain/` modules, never `db`, `services`, `web` or `clients`. A unit test checks this by reading the module's import lines.
2. `place` returns `fill` with the first empty slot, in slot order, where the no-repeat rule allows the suggestion. An empty slot beats any swap, even a better one.
3. With no fillable slot, `place` returns `swap` with the recipe slot whose replacement gives the lowest distinct non-staple ingredient count, only when that count is strictly lower than the plan's current count. Ties break by slot order. Otherwise it returns `none`.
4. `fill` and `swap` skip a slot where the variety rule blocks the suggestion (the no-repeat window or in-plan spacing, using `variety.swap_allowed`), and the search falls through to the next candidate. `leftover` slots are never a target. Staples are ignored when counting. `no_repeat_days=0` behaves as `variety.is_allowed` defines it.
5. Every row of the truth table in Design has a named unit test.
6. Revision `0004` creates `suggestions` and `denied_urls` as ADR-004 gives them. It upgrades a database holding M1 data (plans and slots, including a saved plan) without loss, and `compare_metadata` against `Base.metadata` is empty (the drift check).
7. Deleting a plan deletes its suggestions. Deleting a plan slot a suggestion targets sets `target_slot_id` to NULL and keeps the suggestion.
8. Repository functions round-trip: add, list for a plan, get, set status, delete for a plan, and denied-URL add, check and clear.
9. `factory/validate all` passes.

PRD acceptance tests this task turns on: none (the task says None). F06 to F09 stay pending until T017 and T018. Their skip markers are untouched.

## Design

### UI

None.

### HTTP routes

None.

### Data model

Revision `src/mealie_manager/db/migrations/versions/0004_suggestions.py`, `down_revision = "0003"`. Hand-reviewed after autogenerate.

`suggestions`:

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `plan_id` | Integer, NOT NULL | FK `plans.id` ON DELETE CASCADE |
| `url` | String, NOT NULL | stored as given |
| `domain` | String, NOT NULL | stored as given |
| `status` | String, NOT NULL, server default `pending` | `pending\|approved\|denied\|auto_imported` |
| `title` | String, NOT NULL | |
| `servings` | Integer, nullable | |
| `ingredients` | JSON, NOT NULL | list of display strings |
| `target_slot_id` | Integer, nullable | FK `plan_slots.id` ON DELETE SET NULL |
| `placement` | String, NOT NULL, server default `none` | `fill\|swap\|none` |
| `mealie_recipe_id` | String, nullable | set on import |

`denied_urls`: `url` String PK, `denied_at` `DateTime(timezone=True)` NOT NULL.

ORM classes `Suggestion` and `DeniedUrl` in `db/models.py` match exactly, so the drift check passes. Enum values live in `StrEnum`s in `domain/models.py`: `SuggestionStatus` and `Placement`. The ORM columns stay plain strings, as the rest of the file does.

### Domain API

```python
@dataclass(frozen=True, slots=True)
class PlacementChoice:
    kind: Placement                 # fill | swap | none
    slot: SlotKey | None            # (date, meal) of the target; None when kind is none

def place(
    suggestion_keys: Collection[str],            # the suggestion's ingredient keys
    slots: Sequence[SlotState],                  # the plan's slots (domain/edits.SlotState)
    recipe_keys: Mapping[str, Collection[str]],  # recipe id -> ingredient keys, for cooked slots
    staples: Collection[str],                    # raw or normalised; both work
    cooks: Collection[date],                     # dates this recipe is already cooked (history + plan)
    no_repeat_days: int,
) -> PlacementChoice
```

- Slot order is `(date, MEAL_ORDER rank)`. `place` sorts a copy itself, so callers need not.
- The target is a slot key, not a database id. T017 maps it to `target_slot_id`. This keeps the domain free of DB ids.
- `cooks` is empty for a brand-new web recipe. It is non-empty when the URL resolved to a library recipe that was cooked recently or sits elsewhere in the plan. A slot is allowed when `variety.swap_allowed(cooks, slot.date, no_repeat_days)` is true. The variety function is already public, so it is reused, not copied.
- Current count is the size of the union of non-staple keys over `RECIPE` slots. A `LEFTOVER` slot repeats its source's recipe and adds no key. An `EMPTY` slot adds none.
- The count after replacing slot S is the union over the other `RECIPE` slots plus the suggestion's non-staple keys. A swap is chosen when `min(count) < current`.
- A cooked slot whose recipe id is missing from `recipe_keys` counts as having no keys.

Truth table (each row is one named unit test):

| # | Situation | Result |
|---|---|---|
| 1 | One empty slot, allowed | `fill` that slot |
| 2 | An empty slot and a strictly better swap | `fill` (empty wins) |
| 3 | Two empty slots, both allowed | `fill` the earlier one |
| 4 | Earlier empty blocked by variety, later allowed | `fill` the later one |
| 5 | All empties blocked, a swap strictly lower | `swap` |
| 6 | No empties, swap count equal to current | `none` |
| 7 | No empties, every swap count higher | `none` |
| 8 | Two swaps give the same lower count | `swap` the earlier slot |
| 9 | Later slot gives the lower count | `swap` that later slot (not first-found) |
| 10 | The best swap slot is blocked by variety | `swap` the next best allowed slot |
| 11 | Only leftover slots (plus empty blocked) | `none`; a leftover is never a target |
| 12 | A leftover slot sits between two recipe slots | counted once (no extra keys); target is never the leftover |
| 13 | No slots, or no cooked or empty slots | `none` |
| 14 | Suggestion keys are only staples | count falls only if removing a recipe's keys lowers it; staples never raise the count |
| 15 | Staples in a recipe's keys | ignored when computing the current and new counts |
| 16 | `no_repeat_days=0`, `cooks=()` | allowed, so `fill` or `swap` is possible |
| 17 | `no_repeat_days=0`, `cooks=(d,)` | blocked, falls through (per `is_allowed`) |
| 18 | `cooks` within the window before and after a slot | blocked in both directions (`swap_allowed` is two-sided) |
| 19 | Unsorted `slots` input | same result as sorted (order is by date and meal, not input order) |
| 20 | Raw staples (`" Salt "`) vs normalised (`"salt"`) | same result |

### Integration contracts

None. No Mealie or LLM change.

## Approach

- `domain/models.py`: add `SuggestionStatus` (`pending`, `approved`, `denied`, `auto_imported`) and `Placement` (`fill`, `swap`, `none`) as `StrEnum`.
- `domain/suggestions.py` (new): `PlacementChoice` and `place`, with small private helpers (`_ordered`, `_union`, `_allowed`). It imports `staple_set` (ingredients), `swap_allowed` (variety), `SlotState` and `SlotKey` (edits) and the models. All are in `domain/`, so the layer rule holds, and no private function is copied or exposed.
- `db/models.py`: `Suggestion` and `DeniedUrl`, as in Data model.
- Migration `0004`: `create_table` for both, with `downgrade` dropping `denied_urls` then `suggestions`.
- `db/repositories.py`:
  - `SuggestionRepository(session)`:
    - `add(*, plan_id, url, domain, title, servings, ingredients, placement, target_slot_id=None, status="pending", mealie_recipe_id=None) -> int`
    - `for_plan(plan_id) -> list[Suggestion]` (ordered by id)
    - `get(suggestion_id) -> Suggestion | None`
    - `set_status(suggestion_id, status, *, mealie_recipe_id=None)`, which keeps the recipe id on import
    - `delete_for_plan(plan_id)`
  - `DeniedUrlRepository(session)`:
    - `add(url, denied_at)`, which is idempotent through `session.merge`
    - `is_denied(url) -> bool`
    - `clear() -> int` (rows removed)
  - They stay in the one repositories module, the only place that builds queries. Both take already-normalised input and store it as given (T018 normalises).
- Timestamps: `denied_at` uses `DateTime(timezone=True)`, the existing convention (`Plan.created_at`). The task's `UtcDateTime` type does not exist in the repo, and a new type is not worth adding. The caller passes an aware UTC datetime from the `Clock`. SQLite returns it naive on read, which nothing in this task reads.
- Tests: see the Test Plan.

Files touched: `src/mealie_manager/domain/models.py`, `domain/suggestions.py` (new), `db/models.py`, `db/repositories.py`, `db/migrations/versions/0004_suggestions.py` (new), `tests/unit/test_suggestions.py` (new), `tests/integration/test_suggestion_repository.py` (new), `tests/integration/test_migrations.py` (edit).

## Slices

1. Domain: `Placement` and `SuggestionStatus` enums. `domain/suggestions.py`. `tests/unit/test_suggestions.py` covering the whole truth table plus the purity check.
2. Persistence: ORM models, migration `0004` (autogenerate, then review by hand), and the `test_migrations.py` updates (expected tables, head version, M1-data upgrade, FK behaviours). Confirm the no-drift test passes.
3. Repositories: `SuggestionRepository` and `DeniedUrlRepository`, with `test_suggestion_repository.py` (round-trips, cascade, SET NULL, denied-URL clear).
4. `factory/validate all`. Fix lint, types and any test that asserted the old head version.

## Test Plan

| Criterion | Proof |
|---|---|
| 1 | Unit (`test_suggestions.py`): read `domain/suggestions.py` source, parse its imports with `ast`, and assert every `mealie_manager` import starts with `mealie_manager.domain` and none names `db`, `services`, `web` or `clients`. The module's import list is also checked against a standard-library allow-list. |
| 2 | Unit rows 1, 2, 3, 4. |
| 3 | Unit rows 5 to 9. |
| 4 | Unit rows 10 to 20. |
| 5 | One `test_<behaviour>` per row of the table, named in Slice 1. |
| 6 | Integration (`test_migrations.py`): `EXPECTED` gains `suggestions` and `denied_urls` column sets, so `test_upgrade_creates_expected_tables_and_columns` covers the schema. The existing `test_no_autogenerate_diff` is the drift check. A new test upgrades to `0003`, inserts a saved plan and a slot, runs to head, and asserts the rows survive and `alembic_version` is `0004`. The `"0003"` assertion in `test_existing_plans_read_as_exhaustive_after_0002` is updated to `"0004"`. `test_foreign_key_check_is_clean` still passes. |
| 7 | Integration: insert a plan, a slot and a suggestion targeting it. Deleting the slot leaves the suggestion with a NULL target. Deleting the plan removes the suggestion (via the real `session_factory` from `app.state`, with FK pragmas on). |
| 8 | Integration (`test_suggestion_repository.py`): `add` then `for_plan` and `get` return the stored fields, including the JSON `ingredients` list, `servings=None` and the enum strings. `set_status` changes status and stores `mealie_recipe_id`. `delete_for_plan` removes one plan's rows and leaves another plan's. Denied URLs: `is_denied` is false, then true after `add`; a second `add` of the same URL does not error; `clear` returns the count and `is_denied` is false after. |
| 9 | `factory/validate all`. |

## Risks

- A swap target that is the source of a leftover would leave its leftover slot orphaned (it becomes empty when T018 recomputes leftovers), a result the spec's count rule does not see. The spec says only count decides. T018's apply step uses `recompute_leftovers`, so the plan stays consistent. If this proves wrong in use, that is a follow-up task.
- `swap_allowed` with `cooks=()` always returns true, so for a brand-new web recipe the variety checks never block. The blocking cases only arise when a URL resolves to a library recipe or an already-placed suggestion. The unit tests supply `cooks` to cover them. T017 decides what to pass.
- Alembic autogenerate on SQLite can emit JSON or FK differences. The reviewed migration is written to match the ORM column for column, and the drift test would fail if it did not.
- Existing tests that assert head `0003` break on the new revision. Slice 2 finds and updates them (`test_migrations.py` has one).
- `DateTime(timezone=True)` returns a naive value from SQLite. Nothing here reads `denied_at` back, so it is harmless. A later task that does must treat it as UTC.

## Decisions

- Placement results name the target by slot key `(date, meal)`, not by database id — the domain stays free of persistence ids, and T017 maps the key to `target_slot_id`.
- `place` takes `slots: Sequence[SlotState]` and `recipe_keys` rather than new slot types — `SlotState` is the existing domain view of a plan slot, with no new vocabulary.
- `cooks: Collection[date]` is passed in, and the check reuses public `variety.swap_allowed` — no variety logic is copied, nothing private is exposed, and the one fact the rule needs (when the recipe is cooked) arrives as plain dates.
- Counting uses `RECIPE` slots only — leftover slots reuse their source's keys, so counting them would not change the union.
- `suggestions.target_slot_id` uses `ON DELETE SET NULL`, not CASCADE — regenerate and edits delete and recreate slot rows, and a suggestion must outlive that without an `IntegrityError`.
- `status` and `placement` get server defaults (`pending`, `none`) — the safest values if a row is inserted without them, and consistent with other enumerated columns.
- The task's `UtcDateTime` type does not exist in the repo, so `denied_at` uses `DateTime(timezone=True)` like `Plan.created_at` — introducing a new type is not worth it for one column.
- `set_status` accepts an optional `mealie_recipe_id` — T018 needs to record the import in the same update.
- No unique constraint on `(plan_id, url)` — ADR-004 does not give one, and the "already a suggestion on this plan" drop (ADR-007 step 3) is a T017 pipeline check over `for_plan`.
- `DeniedUrlRepository.add` is idempotent (merge) — denying the same URL twice must not fail.
- Out of scope per the task: the LLM, scraping, queue rendering (T017), approve and deny (T018), and URL normalisation (`normalise_url` is applied by T018 at its call site).
