# T045 notes

- Correctness pass: 3 findings. QA: (1) garbled keys — real, non-blocking spec question; (2) `recipeServings` only — rejected as a defect, spec question; (3) self-referential fixture test — confirmed, Low.
- Not verified: no `MEALIE_TEST_URL`, so contract tests skipped; the recorded reply is hand-written, not a live capture.
- QA could not append to `factory/decisions.md`; the orchestrator added its two lines. QA left an untracked `factory/decisions.md.tmp-unused`; `rm` was denied, so it is still there. Delete it by hand; do not commit it.

## Follow-ups

- Free-text ingredient line hygiene: improve `ingredient_key` (comma tails, nested parentheses, second units); decide on a `recipeYield` fallback (needs intake/ADR-005 change, confirm shape in T052 live smoke); assert literal strings in `test_recorded_v2_8_0_reply_parses_to_three_lines`.
