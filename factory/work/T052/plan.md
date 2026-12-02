# T052 — Browser flows and live smoke test: Plan

Run: RUN-2026-12-02-T052-PLAN

## Goal

Prove in a real browser, at 1280 px and 375 px, that the progress overlay and the Check key / Save
row work. Give the human a hand-run smoke test showing that one Make plan run against a real Mealie
with a real provider key adds at least one web suggestion (ADR-017).

## Acceptance Criteria

All browser criteria run at both 1280 px and 375 px, in `factory/validate test`.

1. **Make plan:** with a background run held at the web-search step by a `threading.Event` (real
   worker thread, no sleeps), the overlay shows `read`, `sort`, `build` = `done`,
   `search` = `running`, `check` = `waiting`. After release the browser is on `/plans/<id>` with
   `plan-grid` visible and no `run-overlay`.
2. **Mealie failure:** with non-default values entered (start, days, people, meals, leftovers) and
   a rejected Mealie key, `run-step-read` is `failed`. **Back to the form** removes the overlay,
   every entered value is still there, **Make plan** is enabled and the URL is still `/`.
3. **Regenerate:** held the same way, the overlay has no `run-step-read`, `sort` = `skipped`,
   `search` = `running`. After release the overlay is gone and `plan-grid` shows at the same URL.
4. **Check key / Save:** on the Add form the two buttons are on one row, Check key left of Save.
   Save is disabled before a check and enabled after it.
5. In the flows above there is no horizontal overflow (form, overlay running, overlay failed, plan
   page, provider form) and every request goes to the live server's origin.
6. **Screen (new-plan):** at 1280 px the "How plans are made" panel is to the right of the form; at
   375 px it is below it. At 375 px the Make plan button, option tiles and the date and number
   inputs are at least 44 px high.
7. **Smoke test:** `tests/smoke/test_plan_run.py` collects with no keys, and each of its cases
   skips when `MEALIE_SMOKE_URL`, `MEALIE_SMOKE_API_KEY` or that provider's key is unset. It stays
   deselected in `factory/validate`.
8. `factory/validate all` passes.

PRD acceptance tests turned on: none (the task lists none). AT-038, AT-039 and AT-040 keep passing.

## Design

No new UI, route, data model or API contract. The only production file that may change is
`src/mealie_manager/web/static/app.css`, and only if a layout assertion or screenshot shows a bug.
Use token variables only.

**Mockup (`factory/design/screens/new-plan.png` and `.html`).** Match layout, components and
states. These differences are already decided (T029, T051) and are not bugs: labels "People" and
"No leftovers", no "10 slots · about 5 recipes to cook" hint, 40 px desktop controls, and the extra
"See your plans" link. The mockup has no overlay; the overlay follows the design standard.

## Approach

Tests only, against what exists. `tests/browser/test_run_overlay.py` already covers overlay
geometry, the failed state and the Regenerate layout by capturing the launcher. Leave it as it is.
The new flows use the **real** launcher thread and hold a step with an `Event`.

### Files

- `tests/browser/conftest.py`: add shared helpers.
  - Move `_assert_same_origin` from `test_settings_cards.py` here as `assert_same_origin`, and
    update its two callers there.
  - `assert_no_overflow(page)`: `documentElement.scrollWidth <= clientWidth`.
- `tests/browser/test_run_flows.py` (new): the Make plan, failure and Regenerate flows.
- `tests/browser/test_settings_cards.py`: extend `test_check_key_and_save_row`.
- `tests/smoke/test_plan_run.py` (new): the ADR-017 live test.
- `README.md`: a short paragraph under "Smoke tests".

### Holding a step

Link a provider through the UI (select `openai` in `#provider-picker`, fill
`#provider-openai-api-key`, click `provider-check`, wait for `provider-save` to be enabled, click
it, expect `provider-card`). Connect Mealie as `test_run_overlay._connect_and_open_form` does,
with at least one `fake_mealie.add_recipe`.

Wrap the fake finder with `monkeypatch`:

```python
release = threading.Event()
search = fake_finder.find_recipe_urls

def held(*args: Any, **kwargs: Any) -> list[str]:
    assert release.wait(timeout=10), "the test never released the search step"
    return search(*args, **kwargs)

monkeypatch.setattr(fake_finder, "find_recipe_urls", held)
```

(Annotate the arguments precisely if preferred.) Call `release.set()` in a `finally` so a failing
assertion never leaves the run blocked, then wait for the run to end (`plan-grid`) inside the
test. Call `release.clear()` before Regenerate. Do not set `app.state.run_launcher` in these tests.
The overlay polls every 700 ms, so use Playwright `expect` and never `wait_for_timeout`.

### Entered values (failure flow)

Use `commit_plan_field` for `#plan-start`, `#plan-days` and `#plan-people`. Checkbox and radio
changes also re-render the form over HTMX, so add a local helper that marks `#plan-form` with
`data-stale`, calls `.check()`, and waits for the marker to vanish. Check `#plan-meal-lunch` first,
then `#plan-leftovers-same_meal`. Then set `fake_mealie.api_key = "rotated-key"`, press Make plan,
and after **Back to the form** assert with `to_have_value` and `to_be_checked`.

### Smoke test

`pytestmark = pytest.mark.smoke`. One test function, `test_make_plan_adds_a_web_suggestion`,
parametrised over the three providers with the same env var names as `test_llm_providers.py`
(define the small mapping locally).

1. Read `MEALIE_SMOKE_URL`, `MEALIE_SMOKE_API_KEY` and the provider key (stripped).
   `pytest.skip` naming the first missing variable, before building anything.
2. `create_app(Settings(secret_key=secret_key, data_dir=tmp_path / "data"))` with **no
   overrides** (real clock, Mealie transport and adapters). Do not use the `app` or `client`
   fixtures, which are wired to fakes. Use `with TestClient(app) as client:`.
3. `set_password(client)`. POST `/settings/mealie` with `base_url` and `api_key`; assert
   `GET /settings` has `mealie-card`.
4. Pick the model as `test_llm_providers._recommended_model` does
   (`choices(provider, create_finder(provider, key).list_models())`, assert a recommendation).
   `link_with_model(client, provider, model, key)`; assert `provider-model` reads
   `Model: <model>`.
5. The temporary database has an empty allow list; add no site rules.
6. `post_plan(client, start=<tomorrow, ISO>, days=1, meals=("dinner",))`. This is the synchronous
   path, which calls the same `run_create` as the overlay run. Assert the final URL is a plan page.
7. Assert `suggestions(page(response))` is not empty. The failure message carries the provider,
   model and the page's `role="status"` texts.

Never put a key in an assert message or print it. The module docstring gives the run command
(`uv run pytest tests/smoke/test_plan_run.py -m smoke`) and the variables. It also says that the
test makes billed calls (including classification of the Mealie library), reads the real Mealie,
and writes nothing to it.

**README paragraph:** the same variables and command, in a few lines.

## Slices

1. Move the origin helper and add the overflow helper in `tests/browser/conftest.py`; existing
   browser tests still pass.
2. `test_run_flows.py`: Make plan then Regenerate (held steps), then the failure flow.
3. Extend `test_check_key_and_save_row`; add the new-plan screen layout test.
4. Look at the screenshots against the mockup. Fix any layout bug in `app.css`; list any other bug
   in the build notes without fixing it.
5. Smoke test and README paragraph.
6. `factory/validate all`. Do not run the smoke test with real keys.

## Test Plan

| Criterion | Test |
|---|---|
| 1, 3, 5 | `test_run_flows.py::test_make_plan_and_regenerate_through_the_overlay[1280, 375]` |
| 2, 5 | `test_run_flows.py::test_back_to_the_form_keeps_the_entered_values[1280, 375]` |
| 4, 5 | `test_settings_cards.py::test_check_key_and_save_row[1280, 375]`: add `to_be_disabled` on `provider-save` before the first check, `to_be_enabled` after it, `_check_fits` on the Add form, and a request listener with `assert_same_origin` |
| 6 | `test_run_flows.py::test_new_plan_screen_matches_the_layout[1280, 375]`: bounding boxes, overflow, full-page screenshot |
| 7 | `env -u MEALIE_SMOKE_URL -u MEALIE_SMOKE_API_KEY -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u GEMINI_API_KEY uv run pytest tests/smoke/test_plan_run.py -m smoke -rs` reports 3 skipped |
| 8 | `factory/validate all` |

Screenshots for QA go to `test-results/`: `new-plan-<width>.png`,
`flow-overlay-<width>.png`, `flow-overlay-failed-<width>.png`,
`flow-regenerate-<width>.png`.

Keep each test function short (about 40 lines) by splitting the setup into helpers.

## Risks

- **Billed calls by accident:** a shell may already hold real keys. Always unset all five
  variables (as in criterion 7) when checking the skip.
- **Flaky holds:** the `Event` wait has a timeout and is released in `finally`. A timeout surfaces
  as a failed run in the overlay, so the test fails rather than hangs.
- **HTMX swap races:** wait for the swap (the `data-stale` marker) before the next form action.
- **Live result can vary:** the smoke test may fail because pages cannot be scraped or no recipe
  suits dinner. That is a finding for the human, and the status text in the message helps.
- **Not proven live:** the smoke test drives the synchronous path, not the worker thread; the
  browser flows cover the thread against fakes.
- **To report, not fix:** the existing README "Smoke tests" text mentions default model constants
  in `config.py`, which no longer exist (ADR-014).

## Decisions

- Hold the web-search step by wrapping `FakeUrlFinder.find_recipe_urls` with an `Event` on the real
  worker thread. This holds a run mid-way through the overlay and needs no change to the fakes.
- The new flows go in `test_run_flows.py` and the existing overlay tests stay. They cover geometry
  and states that the flows do not repeat.
- Extend the existing button-row test instead of writing a second one. It already proves the row at
  both widths.
- The smoke test is parametrised over the three providers, each skipping without its key. "A
  provider key" then means whichever the human has.
- The smoke test uses the synchronous `POST /plans`. It runs the same `run_create` without polling
  or waits.
- The smoke test plans one dinner starting tomorrow with default settings. This keeps cost low and
  still gives a target above zero.
- Mockup copy and size differences already decided in T029 and T051 are not reopened. The task
  allows only layout fixes.
- Add a short README paragraph. A hand-run test needs to be findable.
