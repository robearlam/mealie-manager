# T070 notes

- Correctness pass: 6 findings (medium level). QA confirmed 1-3 and 5 as real but non-blocking, and 4 and 6 as matching the acceptance criteria. None blocking.
- Build evidence: commit 1a2ebf8 exists; QA re-ran `factory/validate all` and it passed.

## Follow-ups
- Further deploy.sh input checks: --volume names (`data:ro`, `a:b`, `-x`, `my vol`), clear error when the --env-file parent directory is missing or unwritable, --tz validation (newline injection, pre-existing), zero-padded ports of 6+ digits, broader .dockerignore patterns for custom env-file names, and tests for these.
