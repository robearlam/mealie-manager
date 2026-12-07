# T066 notes

- Correctness pass: skipped by `review-scope` (5 changed lines).
- Not verified: the suite has not been run inside the factory's OS sandbox. Open risk: the sandbox
  may also block `.env.example`, which `tests/unit/test_packaging.py` reads.
- Guard: the Build agent (and the orchestrator, once, refused) tried to search a saved tool-output
  file outside the project; Build had read its first line before the guard blocked the search.
