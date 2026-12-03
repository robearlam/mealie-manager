# T060 notes

## Carry-forwards
- Real Mealie behaviour is unverified: `MEALIE_TEST_URL` was unset, so contract tests were skipped locally. QA reports that PR CI runs them against v2.8.0.
- If CI shows the partial PATCH in `save_parsed_ingredients` returning 500, apply the plan's named fallback. Do not switch to PUT (ADR-021 rejects it). The fake must match what real Mealie does.

## Correctness pass
5 findings. QA: 1 not confirmed (logged as a Medium non-blocking risk); 2-5 confirmed as Low, non-blocking. Details in `qa.md`.

## CI fix round (2026-12-03)
- CI failed only on the `dateUpdated` spelling (`Z` in detail, `+00:00` in list). Fixed in bf6c37e. Unconfirmed against real Mealie until PR CI reruns (contract tests skipped locally).
- The earlier partial-PATCH risk is settled: the save assertions passed against v2.8.0.
- Second correctness pass: 5 findings, all confirmed as behaviour, none blocking (1 is a spec question, 2-5 Low). QA: Pass With Minor Issues; details in `qa.md`.

## Follow-ups
- Keep run notes (the "not parsed" message) when a later Mealie or AI error stops discovery.
- Harden imported-ingredient parsing (findings 2-5 and the unit list/create gap in the "no database write during Mealie calls" test; see `qa.md`).
