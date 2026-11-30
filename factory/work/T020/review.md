# T020 QA Review

Run: RUN-2026-11-30-T020-QA. Base: b21486c.

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint, typecheck and test all PASS (864 passed, 41 skipped, 3 deselected). No blocking issues. The live key-set path could not be run (no provider keys); it is checked by reading and by mypy only.

## Acceptance Criteria Review

1. Three tests, `test_anthropic_/openai_/gemini_returns_recipe_urls`, with module-level `pytestmark = pytest.mark.smoke`. Each reads its own variable at test time. `_api_key` skips with `"<VAR> not set"` on unset or blank. Met.
2. `_smoke` calls `create_finder(provider, key)` with the default model, `check_key()`, then `find_recipe_urls(["chicken","rice","broccoli"], 3, [])`. It asserts list, `str`, http(s) prefix and `len <= 3`, and does not assert non-empty. Matches the criterion as written. Met. The live branch was not run.
3. The imports are `os`, `pytest`, `registry.create_finder` and `config.DEFAULT_MODELS`, which is the allowed set. Enforced by the AST test. Met.
4. The `-m 'not smoke'` in `addopts` deselects them: 3 deselected in the validate output. Met.
5. Build recorded `uv run pytest -m smoke -rs` giving 3 skipped, 0 failed, with reasons naming each variable. I did not rerun it, since `factory/validate` is the only command I run beyond read-only git. The deselect count and the skip logic agree with it. Met.
6. The README "Smoke tests" section has the command, the three variables, billed and small, by hand and not in CI, and the retired-model and tool-shape hint. Met.
7. `notes.md` records all three defaults as "not yet confirmed" and flags `claude-sonnet-4-5` as past end of life. Met.
8. `factory/validate all` passes. Met.

No `.github/` changes. No earlier acceptance tests touched.

## Correctness Pass Findings

1. Smoke test passes on an empty URL list. Spec question, not a defect. Criterion 2 and the plan's Decisions ("Assertions do not require a non-empty result") state that the test must not assert non-empty, because web search can legitimately return nothing. The reviewer's scenario is real: a retired tool shape that silently yields `[]` would pass. The task's stated bar is non-blocking. Recorded in `factory/decisions.md` for the human to decide whether to tighten it.
2. The provider-name check in `test_smoke_layout.py` is substring-based. Confirmed but trivial. The test also requires exactly 3 `test_` functions and the three variable names. Non-blocking.
3. The marker and env checks search the source text, so a commented-out `pytestmark` line would satisfy the substring check. Confirmed, with a narrow scenario. Unmarked smoke tests would run and bill in CI only if someone with keys in CI deleted the marker, and there are no keys in CI. Non-blocking. An AST check of the assignment would be sturdier.
4. The label uses `DEFAULT_MODELS[provider]` while `create_finder` is called without a model. Not reproducible as a defect. Both resolve to the same registry default (`test_llm_registry` asserts `DEFAULT_MODELS` against the constants). The label would only drift if the registry changed how it picks the default. Rejected.
5. The README says to update `config.py` and `tests/unit/test_llm_registry.py`. Rejected. That test hard-codes all three strings: line 23 (anthropic), lines 67-68 (gpt-5, gemini-2.5-flash), and a `DEFAULT_MODELS` comparison at line 62. The README is accurate.

## Issues

- Low, non-blocking: criterion 2 allows `[]` to pass, so a retired model or a changed search-tool shape can yield a green smoke run (finding 1). It does not block because criterion 2 and the plan forbid asserting non-empty. See the candidate follow-up.
- Low, non-blocking: `test_smoke_layout.py` marker, env-var and name checks are substring-based (findings 2 and 3). It does not block because the layout test is an extra guard beyond the criteria, and it still catches accidental removal.

## Test Coverage Review

- Criteria 1 and 3 have fail-capable guards in `tests/unit/test_smoke_layout.py` (AST import allow-list, three tests, marker, variable names).
- Criteria 4 and 8 are proven by the validate run.
- Criteria 2 and 5 depend on live or keyed runs. Criterion 5's skip path was shown by Build's run. The criterion 2 branch is untested here by design (the factory has no keys). It is covered only by mypy and by reading.
- Not run by QA: `uv run pytest -m smoke` (Build's evidence accepted), and any live provider call.

## Follow-ups

Candidate follow-up task (optional, low priority), to take after a human live run:
- Decide whether to tighten the smoke assertion to require a non-empty list. This needs a decision, since criterion 2 and the plan currently forbid it.
- Make the layout test check `pytestmark` through the AST.
- Human release check: run `uv run pytest -m smoke` with real keys. Update the default models, starting with `claude-sonnet-4-5` (past end of life), and update `notes.md` with the results. T013 and T017 should not make live calls before this.
