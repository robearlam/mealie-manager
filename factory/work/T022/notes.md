# T022 notes

- Plan written. Build pass 1 (0f1183e) was parked: `uv` version and `.env.example` were blocked by permissions.
- A human supplied both in 4be82e4. Build pass 2 (ebfbfed) pinned uv 0.13.10 and added the two tests. `factory/validate all` green (1039 passed, 17 contract skipped).
- Not verified locally: `docker build` (CI docker job covers it), contract tests (need MEALIE_TEST_URL), browser flakiness beyond 3 runs. ADR-005 vs FakeMealie was a read-through only.
- Correctness pass (/code-review medium): 6 findings, all nits. QA ruled Pass With Minor Issues, none blocking.
- Decision: the `cp .env.example .env` placeholder key (under 32 characters) is a spec requirement, not a defect. The README names the variable, the 32+ rule and a generator. QA could not append this to `factory/decisions.md`.
- QA wrote `review.md` as well as `qa.md`; `review.md` is a redundant copy.
- Shipped state: Ship reached (RUN-2026-12-01-T022-SHIP-REV2). Factory ships after this session.

## Follow-ups
- Make `commit_plan_field` robust: skip the wait when the value is unchanged, and fail loudly on unsupported field types.
- Parse the CI workflow YAML in the packaging test instead of slicing text.
- Tie the uv pin and the README uid to checkable sources (the pyproject `required-version`, the Dockerfile `USER`).
- README: quote the start-up error shown when the key is the placeholder.
