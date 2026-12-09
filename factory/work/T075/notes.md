# T075 notes

- Correctness pass: 6 findings (1 "important", 5 nits). QA rejected 1 (README stale; belongs to T078), 2, 3, 6; confirmed 4 and 5 as Low, non-blocking.
- Verified ci.yml job names `validate` and `docker` match release.yml's gate.
- Could not verify: the workflow itself (check-run shell, push-before-tag order); needs a real dry run.

## Follow-ups
- After first dry run: name required CI jobs in one place, clearer refusal message; tighten the "image workflow is gone" test to detect any `docker/build-push-action` user.
- Milestone review: `factory/standards/testing-standard.md` still names `image.yml`.
- T078 README must replace the stale "Published image" text and note `latest` is stale until first release.
