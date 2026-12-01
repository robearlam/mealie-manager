# Plan — T039: Smoke tests and settings browser flow

Task: T039
Run: RUN-2026-12-02-T039-PLAN
Date: 2026-12-02

## Goal

Prove two things the fakes cannot. First, that the real providers (Anthropic, OpenAI, Gemini) list
the models in `PREFERRED_MODELS`, classify recipes and ingredients with strict labels, and run a web
search with the app-chosen model. Second, that the Mealie and AI-provider settings cards work in a
real browser. That includes the typed API key surviving a Test, the Save, Remove, Cancel and
confirmed-Remove paths, the card states at desktop and phone width, and no request leaving the live
server's origin. This task adds tests only. It changes no behaviour and no production code.

## Acceptance Criteria

- [ ] `tests/smoke/test_llm_providers.py` has, for each of the three providers, three tests marked
      `smoke`:
      (a) every entry of `PREFERRED_MODELS[provider]` appears in `list_models()` (the failure names
      the missing entries);
      (b) with the model `pick_model` chooses, `classify_recipes` returns ids that are a subset of
      those sent, with every value a `frozenset` of `Meal`, and `classify_ingredients` returns keys
      that are a subset of those sent, with every value an `IngredientLabel` holding a non-empty
      `canonical_name` and a `bool` `perishable`;
      (c) `find_recipe_urls` with the chosen model returns at most `count` `http(s)` URLs.
      A provider's tests skip when its env var (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
      `GEMINI_API_KEY`) is unset.
- [ ] The smoke module docstring documents how to run the tests, the three env vars, that they are
      billed calls, and what the `PREFERRED_MODELS` check expects (all names present; a wrong name
      is the failure the check catches, and the fix is `config.PREFERRED_MODELS`). The
      "best guesses until T039" comments in the smoke test and in `config.py` are not changed
      here, because the key run is a human step.
- [ ] In `factory/validate test` the smoke tests are deselected (`-m 'not smoke'`), and
      `uv run pytest tests/smoke --collect-only -m smoke` collects them without error.
- [ ] A browser test enters a Mealie URL and key and presses "Test connection". It sees "Connected"
      in `mealie-status`, and the URL and key inputs still hold the typed values. It then presses
      Save, and sees `mealie-card` with `mealie-url` and `mealie-key-mask` (`••••` + last 4). It
      presses Remove then Cancel, and the card is still there. It presses Remove then Remove
      confirm, and `mealie-form` returns with empty fields.
- [ ] A browser test does the same for an AI provider. It selects the provider in `provider-picker`
      (the form swaps to that provider's form), types a key, presses Test, and sees `Valid` in
      `provider-<name>-status` with the key input still holding the typed value. It then presses
      Save, and sees `provider-card` with `provider-name`, `provider-key-mask` and `provider-model`.
      It presses Remove then Cancel, and the card remains. It presses Remove then confirm, and
      `provider-picker` and the add form return.
- [ ] A browser test checks the card states (Mealie form, Mealie card, remove prompt, provider
      form, provider card) at desktop width (1280) and phone width (375). At each width there is no
      horizontal scroll and every `button`/`a.btn` in the settings sections is at least 44 px high
      at 375. The `settings.png` comparison is a manual step (see Risks).
- [ ] A browser test records every request while walking those flows, and none has a netloc other
      than the live server's, apart from `data:` and `blob:`.
- [ ] `factory/validate all` passes.

PRD acceptance tests turned on: none (the task file says "None"). Features touched for context:
F01 (Mealie connection), F02 (provider key test), F21 (preferred models), N2 (classification
labels).

## Design

No new UI, routes or data model. The tests depend on the existing markup and `data-testid`s:

- Mealie: `#mealie-base-url`, `#mealie-api-key`, `mealie-form`, `mealie-status`, `mealie-card`,
  `mealie-url`, `mealie-key-mask`, `mealie-remove`, `mealie-remove-prompt`,
  `mealie-remove-confirm`, `mealie-remove-cancel`.
- Provider: `provider-picker`, `provider-<name>-form`, `#provider-<name>-api-key`,
  `provider-<name>-status`, `provider-card`, `provider-name`, `provider-key-mask`,
  `provider-model`, `provider-remove`, `provider-remove-prompt`, `provider-remove-confirm`,
  `provider-remove-cancel`.

Buttons are found by role and name inside the form: "Test connection" for Mealie and "Test" for the
provider (`exact=True`, as "Test" would otherwise also match "Test connection"). Remove is an `<a>`
with a test id. The confirm control is a `<form data-testid="...-confirm">`, so the test clicks the
`button` inside it.

"Fields still hold the typed values" is already the behaviour under test. The Test button's HTMX
swap targets only `#mealie-test-result` / `#provider-test-result`, so the inputs are untouched. If
the test fails, that is a real bug to report, not something to fix in this task.

## Approach

Files touched (tests only):

- `tests/smoke/test_llm_providers.py`: rewrite the module. Keep `pytestmark = pytest.mark.smoke`.
  Use `PROVIDERS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY",
  "gemini": "GEMINI_API_KEY"}` and `@pytest.mark.parametrize("provider", PROVIDERS)`, so there are
  three test functions (models, classification, search), each parametrised over the providers.
  A module helper `_key(provider)` skips when the env var is empty. A helper `_chosen_model(provider,
  key)` calls `create_finder(provider, key).list_models()`, then `pick_model(PREFERRED_MODELS[...],
  available)`, and fails with a clear message when it returns `None`. The existing assertions are
  reused and tightened per the criteria. Use `create_finder` and `create_classifier` from
  `clients.llm.registry`. The existing `pytest.skip` for a missing key stays: it is an
  environment skip, not pending work.
- `tests/browser/test_settings_cards.py` (new): the flows below. It imports `setup_and_login` and
  `tid` from `tests/browser/conftest.py` and uses the `page`, `live_server`, `fake_mealie` and
  `fake_finder` fixtures, as `test_suggestions.py` does.
- `tests/browser/conftest.py`: add one small helper, `click_in(page, testid, name)` (click the
  `exact` button named `name` inside the element with that test id), only if it is used three or
  more times. Otherwise keep it local.

Browser test notes:

- Mealie flow: `fake_mealie.base_url` and `.api_key` are the working credentials. After Test,
  `expect(...mealie-status).to_contain_text("Connected")`, then `expect(#mealie-base-url).to_have_value(...)`
  and `expect(#mealie-api-key).to_have_value(...)`. After Save, assert the mask equals `••••` plus
  the last four of `fake_mealie.api_key`. After Remove, assert `mealie-remove-prompt` is visible.
  After Cancel, the card is visible and the prompt is gone. After confirm, `mealie-form` is visible
  and both inputs are empty. Also assert `fake_mealie.writes == []`.
- Provider flow (Mealie need not be connected, since the settings page works without it):
  `page.select_option("#provider-picker", "openai")` and wait for `provider-openai-form`, so that
  the HTMX swap on the picker is covered. Then fill `#provider-openai-api-key` with a fake key
  such as `sk-test-9876`. Press Test, expect `Valid`, and expect the input value kept. Press Save,
  expect `provider-card`, the mask `••••9876`, and `provider-model` containing the test preferred
  model from `TEST_PREFERRED_MODELS` (the `m1` seen in `test_suggestions.py`). Then run the
  Remove/Cancel/confirm sequence.
- Card states: one parametrised test over widths `[(1280, 800), (375, 800)]`. It builds the states
  in order (Mealie form, then Save, then card, then Remove prompt; provider form, then card, then
  prompt). At each state it asserts the relevant test id is visible, `scrollWidth <= clientWidth`,
  and, at 375, the bounding-box height of each visible `.btn`, `button` and `a.btn` in the section
  is at least 44. Use `page.set_viewport_size` before navigating, as `test_restyle.py` does.
- Origins: copy the pattern of `test_pages_load_only_from_the_live_server`. Register
  `page.on("request", ...)` before walking the flows, compare netloc to the live server, and keep the
  data/blob exemption.
- Screenshots are not committed. If a developer wants the visual check, they run the flow headed
  (see Risks).

No change to `pyproject.toml`: the `smoke` marker and `-m 'not smoke'` already exist.

## Slices

1. Smoke tests: rewrite `tests/smoke/test_llm_providers.py` and its docstring. Confirm with
   `uv run pytest tests/smoke --collect-only -m smoke` and a plain `uv run pytest tests/smoke`
   (all deselected).
2. Browser test, Mealie card flow (Test keeps values, Save, Remove, Cancel, confirm).
3. Browser test, provider flow (picker, Test, Save, Remove, Cancel, confirm).
4. Browser tests, card states at both widths, and the no-external-request check.
5. `factory/validate lint`, `typecheck`, then `factory/validate all`.

## Test Plan

| Criterion | Proof |
|---|---|
| Smoke tests exist and collect | `uv run pytest tests/smoke --collect-only -m smoke` lists 9 tests (3 kinds x 3 providers); a default `factory/validate test` run shows them deselected |
| PREFERRED_MODELS check | `test_preferred_models_are_available[<provider>]`, run by hand with real keys |
| Classification and search with live providers | `test_classification_returns_strict_labels[<provider>]`, `test_web_search_returns_urls[<provider>]`, by hand |
| Mealie card flow | `tests/browser/test_settings_cards.py::test_mealie_connection_card_flow` |
| Provider card flow | `...::test_ai_provider_card_flow` |
| Card states at desktop and phone width | `...::test_settings_card_states_fit_at_width[1280]` and `[375]` |
| No external request | `...::test_settings_flows_make_no_external_requests` |
| Whole suite | `factory/validate all` |

All browser tests use the fakes (`FakeMealie`, `FakeUrlFinder`), a `FixedClock` and a temp SQLite
database, so they are deterministic and offline. Smoke tests are the only tests that use the
network, and they never run in `factory/validate`.

If the browser tests expose a real bug (for example, a Test swap clears the typed key), do not fix it
here, because behaviour changes are out of scope. Report it in the task record and mark nothing as
passing.

## Risks

- The model names in `PREFERRED_MODELS` may be wrong. Only a human run with real keys shows this.
  The plan delivers the check, not the confirmation. The hand run is a release step.
- Real provider output can vary: web search may return fewer URLs than asked, or classification may
  omit keys. The assertions therefore check subsets, types and bounds, not exact counts.
- Visual comparison with `factory/design/screens/settings.png` cannot be automated without a
  pixel-diff dependency, and none is allowed. The automated parts are visibility, no horizontal
  scroll and 44 px targets. The human compares a headed run at both widths with the PNG before release.
- HTMX swap timing: use `expect(...)` auto-waiting on the test ids, never fixed sleeps. After the
  picker `change`, wait for the new form's test id.
- "Test" button name matching: use `exact=True`.
- Font loading may delay layout measurements at 375. Wait for `document.fonts.ready` before reading
  bounding boxes, as the restyle test does.

## Decisions

- Nine smoke tests via parametrisation, not one combined test per provider: a wrong model name should
  not hide a classification failure, and the by-hand report shows which part failed.
- Check every `PREFERRED_MODELS` entry against `list_models()`, not only the first: the PRD (F21)
  falls back through the list, so a wrong later name is also a latent bug.
- Keep the env-var `pytest.skip` in the smoke tests: a missing key is an environment condition, and
  the pending-test ban covers only unbuilt features.
- Leave the "best guesses until T039" comments alone: the plan can't confirm the names, so
  changing the comments would claim something untested.
- Test the provider flow without a connected Mealie, because the AI section is independent, which
  keeps the test small.
- Automate only measurable parts of the settings.png check (visible, no overflow, 44 px targets, no
  external origins). The pixel comparison is manual, because adding an image-diff dependency is not
  justified.
- The browser tests live in a new file, `test_settings_cards.py`, not in an existing one, so each
  flow file stays about one flow.
