# T073 notes

- Correctness pass ran (medium): 6 findings. QA confirmed 1 (describe fallback, non-blocking), 3 as low/non-blocking, 1 coverage gap, rejected leading-zero finding (plan's `\d+` regex is specified).
- Build could not set the executable bit (sandbox denied chmod); file is 100644. Callers use `python3 deploy/release/version.py`, so not blocking. Could not verify it myself.
- QA could not re-run `mypy --strict deploy/release/version.py`; relied on the build record.

## Follow-ups
- Tighten `describe`: fall back to 0.0.0 only when git reports no tags; otherwise exit 1 with git's stderr (shallow or tagless CI checkout).
- `describe` should use the highest release tag on HEAD, to agree with `next`.
- Report git's own message for `rev-parse` failures other than "not a repository" (dubious ownership).
- Add tests for the "git is not installed." and "No commits yet." paths.
- Set the executable bit: `git add --chmod=+x deploy/release/version.py`.
