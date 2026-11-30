# T020 Build record

Run: RUN-2026-11-30-T020-BUILD

## Summary

Added three by-hand live smoke tests (Anthropic, OpenAI, Gemini) that build the adapter with
`create_finder(name, key)`, call `check_key()`, then `find_recipe_urls(["chicken", "rice",
"broccoli"], 3, [])` and assert a list of at most 3 http(s) URL strings. Each skips with
`<VAR> not set` when its key variable is unset or blank. Added a unit test that keeps the
smoke module's import allow-list and marker rules true, a README "Smoke tests" section, and the
model status notes. No `pyproject.toml` change: `uv run pytest -m smoke` overrides the
`-m 'not smoke'` in `addopts` (last `-m` wins), verified by running it.

Default models were not changed (no keys, nothing to confirm). `notes.md` records all three as
not yet confirmed and flags `claude-sonnet-4-5` as past its announced end of life.

The planner's headings were not checked separately beyond the build template headings below.
Live paths could not be exercised (no provider keys); they are checked by mypy and by the
layout test.

## Files Changed

- `tests/smoke/__init__.py` (new)
- `tests/smoke/test_llm_providers.py` (new)
- `tests/unit/test_smoke_layout.py` (new)
- `README.md` (Smoke tests section)
- `factory/work/T020/notes.md` (new, model status)
- `factory/work/T020/build.md` (this record)

No CI changes, no new dependencies.

## Validation Evidence

- `uv run pytest -m smoke -rs`: `3 skipped, 905 deselected`; reasons `ANTHROPIC_API_KEY not set`,
  `OPENAI_API_KEY not set`, `GEMINI_API_KEY not set`. 0 failed, 0 errors.
- `factory/validate all` (first run): lint failed on formatting of
  `tests/unit/test_smoke_layout.py`; fixed with `uv run ruff format`.
- `factory/validate all` (final): PASS 3/3.
  - lint: PASS, 149 files formatted
  - typecheck: PASS, 144 source files
  - test: PASS, 864 passed, 41 skipped, 3 deselected (the smoke tests), 3 warnings

## Acceptance Tests Enabled

None. The task lists no PRD acceptance tests (`Acceptance tests:` line empty), so
`factory/backlog/acceptance.toml` is unchanged.
