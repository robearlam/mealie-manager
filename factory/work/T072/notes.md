# T072 notes

- Plan, Build (7660046) and QA all passed first time. QA: Pass With Minor Issues.
- Correctness pass: 2 findings (both nits). QA rejected the cache-keys one (uv skips a missing git key) and the `deploy.sh` half of the Docker-version one (M15 scope, ADR-027).
- Unverified: no Docker build was run locally. The CI `docker` job checks it.

## Follow-ups
- `docker-compose.yml` `build: .` never passes `APP_VERSION`, so compose-built images show 0.0.0. ADR-027 doesn't list compose. Consider handling it in M15.
