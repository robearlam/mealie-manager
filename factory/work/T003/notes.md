# T003 notes

## Decisions
- POST routes render 200 in place (HTMX partial or full page) and 422 on invalid fields; intentional departure from the design standard's 303. htmx is configured via meta `htmx-config` to swap 422.
- Round 1 QA: Issues Found (blocking: htmx didn't swap 422). Build fix 24c16d3 / add8048. Round 2 QA: Pass With Minor Issues.

## Correctness pass
- Round 1: 7 findings. QA confirmed 1 blocking (htmx 422), 2 Medium/Low non-blocking (InvalidURL 500, no redirects), rejected/spec-bound the rest.
- Round 2: 4 findings, all variants of round 1; none blocking.

## Unverified
- Contract tests (tests/contract) and harness login/cleanup never ran against a real Mealie (no MEALIE_TEST_URL). First CI with pinned Mealie is the real test; fake and client response shapes may need to change together.
- No real-browser test of the htmx 422 swap (T010 browser flows).
- QA could not append round 2 to factory/decisions.md; severity calls are in qa.md only.

## Follow-ups
- "Mealie settings hardening": map httpx.InvalidURL/DecodingError to MealieUnreachableError (client built outside try; e.g. `http://[abc` gives 500); clearer 3xx/redirect message; resolve stored key once in save(); dedupe Mealie error message text; fix services -> web/messages upward import.
