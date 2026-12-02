# T044 Plan — Model picker browser flow and smoke tests

Run: RUN-2026-12-02-T044-PLAN. Epic E15, milestone M5. Depends on T041 and T042 (both merged).

## Goal

Prove in a real browser, at 1280 px and 375 px, that Check key, choose, Save, Change model then
Cancel, and Change model then Save work. Update the live provider smoke tests so that, when a human
runs them with real keys, they show whether each provider's recommended model completes a
web-search request and a classification request. This task changes no behaviour.

## Acceptance Criteria

PRD acceptance tests this task turns on: none (task file). AT-029, AT-030 and AT-031 stay passing.

1. In a browser, on the openai add form, `provider-save` is disabled before a check and there is no
   `provider-model-select`.
2. After `provider-check`, the status reads `Key accepted — choose a model`, the select is shown,
   the recommended model is selected although it is not the newest, its option reads
   `<id> (recommended)`, and `provider-save` is enabled.
3. Choosing a model other than the default and saving shows `provider-card` with
   `Model: <chosen id>`.
4. `provider-change-model` shows the select with the stored model selected, plus
   `provider-model-save` and `provider-model-cancel`.
5. Choosing another model and then Cancel removes the select and leaves `Model: <old id>`, also
   after a page reload.
6. Choosing another model and then Save shows `Model: <new id>`, also after a page reload.
7. At both widths, each of these states (add form, checked, card, changing) is visible with no
   horizontal overflow. At 375 px the visible buttons, button links, selects and the key input in
   these states are at least 44 px high.
8. Every request the flow makes goes to the live server's origin.
9. Each smoke test lists the key's models and applies `domain/modelchoice.choices`. It fails,
   naming the provider, if there is no chat model or no recommended model. The classification and
   web-search tests use the recommended model only, with no fallback to the newest.
10. With the three key variables unset, `tests/smoke` imports, collects and reports 9 skipped.
    `tests/unit/test_smoke_layout.py` passes unchanged.
11. The AI providers section matches the layout, components and states described under Design, at
    desktop and phone width.
12. `factory/validate all` passes.

## Design

**UI.** No markup change is planned. The templates involved are `partials/ai_providers.html`,
`provider_add_form.html`, `provider_status.html`, `provider_card.html` and
`provider_model_field.html`.

`factory/design/screens/settings.png` predates the picker: its three provider rows are superseded
by ADR-013 and ADR-014. What still binds from the mockup:

- the settings section layout (intro column left, panel right at desktop; one column on phones);
- a bordered card for the linked provider with name, muted detail lines and quiet actions;
- field label above a full-width control;
- one primary button (Save), with Check key secondary and Cancel quiet;
- tinted status line (success or error), colours from tokens only.

Build compares screenshots of the four states at both widths against this list. Take them with a
temporary `page.screenshot` into a temporary directory, and remove those lines before finishing.

If a layout defect shows (overflow, a clipped or overlapping control, a target under 44 px), fix it
in `src/mealie_manager/web/static/app.css` only, using token variables. The likeliest place is the
card's editing state, where `form.summary-actions` holds both the model `.field` and `.actions`.
Any other bug (behaviour, template, route) is reported in the build record, not fixed.

No API, data model or route change.

## Approach

Files:

- `tests/browser/test_settings_cards.py`: add one test parametrised over width.
- `tests/smoke/test_llm_providers.py`: require the recommended model.
- `src/mealie_manager/web/static/app.css`: only if a layout defect shows.

**Browser test** `test_model_picker_flow(page, live_server, fake_finder, width)`:

- Take the `fake_finder` fixture (the same instance the app uses) and, before the flow, set
  `fake_finder.models` to invented ids where the recommendation is not the newest, for example
  `ModelInfo("gpt-9", 30, True)`, `ModelInfo("gpt-9-mini-2099-01-01-preview", 20, True)`,
  `ModelInfo("gpt-8", 10, True)`. The long id also stresses the phone width. Pick the `openai`
  provider so that the `mini` family rule applies.
- Leave the shared fake's default models and the existing `_provider_test` / `_provider_save`
  helpers unchanged; other tests rely on `o1`.
- Flow: set viewport, `setup_and_login`, go to `/settings` (no Mealie connection is needed), check
  criteria 1 and 2, choose `gpt-8`, Save (card `gpt-8`); Change model (`gpt-8` selected), choose
  `gpt-9`, Cancel (still `gpt-8`), reload; Change model, choose `gpt-9`, Save (`gpt-9`), reload.
- Wait on `expect(...)` after every HTMX action (status text, select count 0, `provider-model`
  text). No sleeps. Read the selected option's label with
  `page.locator(tid("provider-model-select")).locator("option:checked")`.
- Reuse `_check_fits` for each state (testids `provider-openai-form` before and after the check,
  `provider-card`, `provider-model-select`). Extend its phone selector from
  `main button, main a.btn` to also cover `main select` and `#ai-providers input`.
- Record `page.on("request", ...)` from the start and assert same origin, filtering `data:` and
  `blob:` as the existing origin test does.
- Keep the test body readable by splitting it into small helpers (check, change then cancel,
  change then save).

**Smoke tests.** In `tests/smoke/test_llm_providers.py`:

- Replace `_chosen_model` with `_recommended_model(provider, key) -> str`: list the models, apply
  `choices`, assert it is not None, assert `found.recommended is not None` (message names the
  provider and lists the chat model ids), return `found.recommended`.
- `test_the_key_lists_chat_models` calls it, so it also checks that a recommendation exists.
- The classification and web-search tests keep their assertions and use that model. "Completes"
  means the request returns without an `LlmError`; keep accepting an empty URL list.
- Keep three test functions, each with `@pytest.mark.parametrize("provider", PROVIDERS)`, the
  module `pytestmark`, the env-var skip and the current imports, because
  `tests/unit/test_smoke_layout.py` enforces them. No model name anywhere.
- Update the module docstring: the tests use the recommended model (ADR-014); remove the sentence
  saying the full live check is T044; say that a failure is reported for a decision.

## Slices

1. Add the browser test and the `_check_fits` selector extension. Run
   `uv run pytest tests/browser/test_settings_cards.py`.
2. Fix any layout defect in `app.css`; take and review the screenshots (criterion 11).
3. Update the smoke module. Check it keyless with
   `env -u ANTHROPIC_API_KEY -u OPENAI_API_KEY -u GEMINI_API_KEY uv run pytest tests/smoke -m smoke`
   (expect 9 skipped) and run `uv run pytest tests/unit/test_smoke_layout.py`.
4. `factory/validate all`.

## Test Plan

| Criteria | Proof |
|---|---|
| 1 to 6 | `test_model_picker_flow[1280]` and `[375]` in `tests/browser/test_settings_cards.py` |
| 7 | `_check_fits` calls in the same test, with the extended selector |
| 8 | request-origin assertion at the end of the same test |
| 9 | review of the smoke module; live proof is the human run, outside this task |
| 10 | the keyless smoke command in slice 3 and `tests/unit/test_smoke_layout.py` |
| 11 | screenshot review in slice 2, plus criterion 7 |
| 12 | `factory/validate all` |

The extended `_check_fits` also runs in the existing `test_settings_card_states_fit_at_width`; a
failure it newly exposes there is a layout defect and is fixed the same way.

## Risks

- A shell that already exports provider keys would make real, billed calls. Build must run smoke
  tests only with the three variables unset, as in slice 3; running them is out of scope.
- A recommended model may lack web search, or a family may match nothing on a real key. The smoke
  test then fails; this is reported for a decision, and no model name is added to the code.
- The web-search smoke test cannot tell "searched and found nothing" from a tool that silently did
  nothing, since an empty list passes (existing T020 position).
- HTMX swaps can race the assertions; every action is followed by a waiting `expect`.

## Decisions

- The browser flow is a new test in `tests/browser/test_settings_cards.py` with its own fake model
  list — the default fake has no family marker, so it cannot show a recommendation being selected.
- The browser flow uses the `openai` provider with invented ids, the recommended one not newest —
  this separates "recommended selected" from "first selected".
- The smoke tests fail when a provider has no recommended model, with no fallback to the newest —
  the task asks to confirm the recommended model, and a fallback would hide that none exists.
- A web-search smoke request "completes" when it raises no `LlmError`; an empty URL list still
  passes — a live search may find nothing, and the T020 position stands.
- "44 px targets" covers selects and the key input as well as buttons and button links — the model
  dropdown is the new control.
- The settings mockup binds only for section layout, card, field and button styling — its provider
  rows are superseded by ADR-013 and ADR-014.
