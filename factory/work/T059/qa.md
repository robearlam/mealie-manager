# T059 QA — Card highlighting by canonical name

Task: T059
Run: RUN-2026-12-03-T059-QA
Date: 2026-12-03
Base: 72f6778c6607acadd9722e47870e894c03262247
Head: 8caaacc

## Verdict

**Pass With Minor Issues**

All the task's acceptance criteria are met, and `factory/validate all` passes in QA's own run. No
blocking issues. There are five non-blocking issues, all Low (see Issues). The mockup comparison
was done by eye on screenshots from QA's own test run, because `factory/validate screens` is not
configured. Wrapping onto a second line could not be seen.

## Acceptance Criteria Review

Task criteria (task file) and plan criteria (plan.md), with evidence:

| # | Criterion | Result | Evidence |
|---|---|---|---|
| Task 1 / Plan 1, 2 | AT-050 enabled and passes; AT-018 unchanged and passes | Met | `git diff base..HEAD -- tests/acceptance/test_f49_card_highlighting.py` removes only the two skip lines and the unused `import pytest`. No assertion changed. `test_f17_suggestion_saving.py` is not in the diff. `acceptance.toml` AT-050 `enabled = true`. Both pass in QA's `factory/validate all` (1653 passed). |
| Plan 1 | Canonical-name match highlights the raw key, keeping its text | Met | `planning.py:451` passes `shared_ingredients(row.ingredients, labels, ignore, plan_keys)`. `plan_keys` holds resolved names (`recipe_keys` built through `resolve` at `planning.py:365-368`). `shared_ingredients` returns the raw keys (`suggestions.py:55-67`). The template still renders `{{ name }}` from `item.ingredients`. |
| Plan 2 | Without a provider, matching is by name | Met | `ClassificationService.labels()` returns empty without an active provider (`classification.py:126-127`). `resolve` then uses the key itself. AT-050 test 2 passes. |
| Task 2 / Plan 3 | A staple is never highlighted, even when its label's canonical name is in the plan | Met | `resolve` drops a key when the key or its canonical name is a staple (`ingredients.py:74`). `ignore = staple_set(staples)` is normalised. Covered by two unit tests and the new integration test. `classify_suggestion` labels every suggestion key, staples included, so the integration test really has a staple carrying a label. |
| Plan 4 | Shared span: `chip` plus `data-shared="true"`; others `pill-plain` with no attribute | Met | `plan_grid.html:91` uses the same `name in item.shared_keys` condition for both. Asserted by the new integration test, and by AT-050 through `attrs.get("data-shared")`. |
| Plan 5 | Saving, placement and the card's ingredient text and order unchanged | Met | `names_in` still feeds `suggestion_saving` (`planning.py:435-436`). Placement is untouched. `test_chips_for_names_the_plan_uses_and_pills_for_the_rest` (unchanged) asserts the card text `chicken onion salt` in order. |
| Task 3 / Plan 6 | Matches `web-suggestions.png` pills at desktop and phone width | Met by visual check; wrapping not observed | `factory/validate screens` fails: "not configured in factory.toml [validate]". Instead, QA read `test-results/suggestion-cards-1280.png` and `-390.png`, which QA's own `validate all` run regenerated, beside the mockup. Shared ingredients are saffron chips with a dot and the others are outlined pills (`lime`), in one wrapping row inside the card, as in the mockup. There is no CSS change. No captured card had enough pills to wrap, so wrapping onto a second line is not evidenced. The template keeps inline spans separated by spaces, and the `.ingredients` CSS is unchanged from when T030 shipped it. The other differences from the mockup (separate page, header, notice) predate this task (T030 decision). |
| Task 4 / Plan 7 | `factory/validate all` passes | Met | QA run: lint PASS (234 files), typecheck PASS (229 files), test PASS (1653 passed, 49 skipped, 12 deselected). Contract tests skipped because `MEALIE_TEST_URL` is not set. |

Design and standards:

- The code follows the plan's design. `shared_ingredients` sits in `domain/` and is pure. It is
  built on the shared resolver, as AGENTS.md requires: "planner, insights and suggestions must not
  re-implement" reuse. No logic was added to the template beyond the existing membership test.
  Imports still point downward, and `domain/ingredients.py` imports only `domain.models`, so there
  is no cycle.
- No route, schema, dependency or `.github/` change (`git diff base..HEAD -- .github/` is empty).
- Earlier acceptance files: only `test_f49_card_highlighting.py` was touched, and only its skip
  markers were removed. No assertion of an active test was weakened.

## Correctness Pass Findings

1. **[pre_existing] `services/classification.py:149`: a failed ingredient classification during
   discovery leaves suggestion keys unlabelled.** Confirmed as described, but it is **not a T059
   defect**. The failure is logged, and `_pending` covers library keys only, so a later plan view
   compares that key by its raw text. The result is a missed highlight and a "new" ingredient in
   the saving. This is the documented "classification never blocks" degradation (T038 plan
   decision, ADR-011). The highlight falls back to C10's "by name" rule, and the saving existed
   before this task. Recorded as Low, non-blocking: an edge case under provider failure, outside
   normal use, and the task puts how reuse is worked out out of scope.
2. **[nit] `domain/suggestions.py:55`: `shared_ingredients` lives outside `domain/insights.py`.**
   **Spec question; the decision stands.** This contradicts the recorded T059 plan decision that
   puts raw-key matching in `domain/suggestions.py`. Resolution: the AGENTS.md and ADR-010 rule
   covers plan *figures*, meaning the summary numbers, the slot `shared-<ingredient>` chips with
   counts, and the suggestion saving. They must come from `domain/insights.py` rather than
   template logic. Card highlighting is a set-membership view, not a figure. It was computed in the
   service (`names_in & plan_keys`) before this task, and it now uses the shared resolver in a pure
   domain function, which is the rule's intent. Not a reason to send work back. This resolution
   belongs in `factory/decisions.md` (see the note under Issues).
3. **[nit] `tests/integration/test_suggestion_saving_routes.py:100`: the staple test finds spans
   across the whole page.** Confirmed as a test-robustness weakness, Low, non-blocking. The
   `spans` dict is keyed by text over every classed `<span>` on the page, so a later span whose
   text is exactly `rice` or `chicken stock` would override the card's span. Today slot chips read
   `rice ×N` and the test passes on the right elements. It follows the pattern of the existing
   `test_chips_for_names_...` test at line 81. Scoping to the elements after
   `suggestion-ingredients`, as AT-050's `_card` does, would be tighter.

Carry-forwards from Build:

- `data-shared="true"` is not in the design standard's `data-testid` / attribute vocabulary. This
  is the plan's recorded decision, because the task allowed a note instead. Low, non-blocking,
  needs a standards update.
- `factory/validate screens` is not configured. The criterion was checked by eye instead (see
  above). Non-blocking.
- The browser test was extended with two screenshots, a visible-shared-chip check and an extra
  `lime` ingredient, although the plan said "no new browser test". No new test function was added,
  and existing assertions are unchanged. `lime` only adds an outlined pill and changes no asserted
  value (placements, approve/deny and writes are unaffected). This is a small deviation from the
  plan and adds useful coverage. Low, non-blocking.
- Captured pills did not wrap. This is listed under criterion 6 as not observed.

## Issues

No blocking issues.

Non-blocking:

| Sev | Issue | Why it doesn't block |
|---|---|---|
| Low | A failed suggestion classification leaves keys matched by raw text (correctness finding 1, `classification.py:149`), which existed before this task. | Only under provider failure. Falls back to C10's by-name rule. How reuse is worked out is out of scope. |
| Low | The staple integration test selects spans page-wide, not inside `suggestion-ingredients` (`test_suggestion_saving_routes.py:100`). | It passes on the right elements today. It is a robustness gap, not a wrong result. |
| Low | `data-shared` is missing from the design standard's vocabulary. | Recorded plan decision. No test reads the standard. |
| Low | The browser test was extended (screenshots, `lime`) against the plan's "no new browser test". | No assertion was weakened. It adds coverage. It is a small deviation from the plan. |
| Low | Wrapping onto a second line at either width was not seen, and `factory/validate screens` is not configured. | No CSS changed. The inline span structure is unchanged from T030. |

Spec question: correctness finding 2 (location of `shared_ingredients`) is resolved above, and the
plan decision stands. **Note for the orchestrator:** this resolution was not appended to
`factory/decisions.md`. QA's session has no edit tool, and appending would have meant rewriting the
779-line shared log in full. Please append:

> - T059 (RUN-2026-12-03-T059-QA): `shared_ingredients` stays in `domain/suggestions.py` — the "plan figures come from `domain/insights.py`" rule covers summary, slot chips and savings; card highlighting is a membership view built on the shared resolver, so the plan decision stands (spec question, non-blocking).

### Candidate follow-up task

"Suggestion card highlighting: hardening and standards"

- Add `data-shared="true"` (on a shared ingredient span inside `suggestion-ingredients`) to the
  design standard's vocabulary.
- Scope the staple integration test's span lookup to the card's ingredient spans.
- Re-classify unlabelled suggestion keys on a later run (or on plan view with a provider linked),
  so a transient classification failure does not leave a permanent raw-text match.
- Configure `factory/validate screens` and capture a suggestion card with enough pills to wrap at
  390 px.

## Test Coverage Review

- **Unit (`tests/unit/test_suggestions.py`)**, five tests, one for each case in the plan:
  - the raw key is returned for a canonical match;
  - an unlabelled key is matched by its own text;
  - a staple key with a matching label is left out;
  - a key whose canonical name is a staple is left out;
  - empty keys and empty plan names give an empty set.

  These cover the domain function's edge cases.
- **Integration**: the new staple test covers task criterion 2 and plan criteria 3 and 4 through
  the route. It would fail without the change, because before the change no span carried
  `data-shared`.
- **Acceptance**: AT-050 test 1 would fail without the change. The old `names_in & plan_keys` held
  `chicken breast`, so the raw key `chicken breasts, diced` was not highlighted, and no span carried
  `data-shared`. Test 2 fails before the change only on the missing attribute, which is criterion
  4's contract. AT-018 covers the saving, which is unchanged.
- **Browser**: the extended suggestions flow checks that a shared chip is visible, and it produces
  the screenshots for the mockup check.
- **Not run**: contract tests (`MEALIE_TEST_URL` unset). No criterion depends on them, because
  this task makes no Mealie client change. `factory/validate screens` is not configured, which
  affects criterion 6 (checked by eye instead, wrapping unobserved).
