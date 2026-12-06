# T064 notes

- Correctness pass: 3 findings. QA rejected 2 (finder is built per run; names are already a unique set) and accepted 1 as non-blocking (no cap on the dish-name list). ADR-023 and AT-056 specify the full list.
- Build b5bbcb1; `factory/validate all` passed (1916 passed, 21 skipped), reproduced by QA.

## Follow-ups
- Cap the number or length of avoided dish names in the search prompt for very large libraries. This needs a spec decision first, since AT-056 asserts the full list.
