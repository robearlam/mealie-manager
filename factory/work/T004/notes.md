# T004 orchestrator notes

- Session resumed with Build already committed (d503745) and build.md written. I re-ran `factory/validate all`: PASS (286 passed, 66 skipped). Advanced Build to QA.
- Correctness pass: an earlier note said 8 findings. The pass I ran this session returned 5 (1 important, 4 nits), and I passed all 5 to QA. The other 3 from the earlier note were not in this run's output, so QA never saw them. I could not recover them.
- QA verdict: Pass With Minor Issues, no blocking issues. QA re-ran `factory/validate all`: PASS (286 passed, 66 skipped).
  - Finding 1 (malformed recipe aborts refresh): confirmed, non-blocking, matches the plan's design.
  - Finding 2 (truncated listing empties cache): partly confirmed, Low.
  - Finding 3 (services imports web.messages): confirmed, Low. `services/settings.py` did this before T004.
  - Finding 4 (`_bounded_int` accepts `1_0`, `+5`): confirmed, Low.
  - Finding 5: the 200-on-failure behaviour was rejected as a defect (the plan decided it). The `plan_view` client point was confirmed, Low.
- Unverified: contract tests did not run (no MEALIE_TEST_URL), so the real Mealie shapes for `list_recipes` and `get_recipe` are unchecked.

## Follow-ups
- Harden library refresh: tolerate a malformed recipe per recipe, move the message constants out of `web/`, share integer parsing, drop the Mealie client from `plan_view`, and run the contract tests against a real Mealie.
