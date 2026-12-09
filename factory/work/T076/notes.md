# T076 notes

- Build eebfa86; validate all green (2041 passed, 32 skipped). Verified commit exists.
- Correctness pass: 4 findings (all nit). QA rejected #2, accepted #1/#3/#4 as non-blocking. Verdict: Pass With Minor Issues.
- shellcheck not run directly (denied); the repo's shellcheck test in the suite passed.

## Follow-ups
- Parse docker-compose.yml as YAML in test_compose_version.py instead of raw text.
- Print a stderr note when deploy.sh falls back to 0.0.0.
- T078 to document setting APP_VERSION for plain `docker compose up --build`.
