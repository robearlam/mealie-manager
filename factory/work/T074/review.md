# QA Review — T074: Harden the version helper

Run: RUN-2026-12-09-T074-QA
Base commit: dff2acbdadd2c6cb4cf2e0e7fd4fd16b0929c010

## Verdict

Pass With Minor Issues

`factory/validate all` reproduced: lint pass, typecheck pass (268 files), test 2029 passed, 48 skipped, 12 deselected. No blocking issues. Non-blocking notes are below.

## Acceptance Criteria Review

1. Pass. `_describe` falls back to `0.0.0+g<sha>` only when stderr matches `NO_TAG`. Any other describe failure, or a success that doesn't match `DESCRIBED`, goes through `_fail(_git_failure(...))`, so stdout stays empty. Covered by `test_describe_failure_other_than_no_tag_exits_with_git_message`. The commit after the tag means describe really runs, and the fake git fails it with "fatal: boom".
2. Pass. `git tag --points-at HEAD` plus `max` of the release versions gives the same source and rule as `next`. `test_describe_picks_the_highest_release_tag_on_head` runs both tag creation orders, with `v9.9.9-rc1` ignored, and expects `0.10.0`.
3. Pass. `main` prints "Not a git repository." only when stderr says so, and otherwise prints git's message. `test_dubious_ownership_shows_git_message` covers `describe` and `next --bump patch`. AT-065 covers the real not-a-repository case.
4. Pass. `test_git_not_installed` and `test_describe_with_no_commits` exist and assert exit code, stderr and empty stdout. Each failure in criteria 1 and 3 also has a test.
5. Pass. `git ls-files --stage deploy/release/version.py` shows `100755`, and the diff shows the mode change 100644 to 100755.
6. Pass. The only new import is `os`, from the standard library. `factory/validate all` passes. `tests/acceptance/test_f64_version_helper.py` is not in the diff stat, so it is unchanged. The `run_version` change is an optional keyword, so existing callers are unaffected.

No mockup is named, so there is no screen check. No `.github/workflows/` change. No packs. No earlier acceptance test files were touched except the helper module `release_helpers.py`. Its change is additive (optional `path` keyword) and weakens no assertion.

The new tests use `Repo`, `run_version` and a fake `git` script on `PATH`. They define no subclass or stand-in of an internal interface, so the D-044 rule is not triggered.

## Correctness Pass Findings

1. `version.py:63`, `No commits yet.` hides other `rev-parse --short=7 HEAD` errors. Confirmed as a nit, but it follows the plan: "failure -> `No commits yet.` exit 1" is a recorded design decision. Spec question, non-blocking. Decision logged.
2. `version.py:82`, substring match on git's English stderr. Partly rejected. `_git` forces `LC_ALL=C`, so the wording is stable, and both known phrases are matched. Unknown wording fails closed (exit 1 with git's message), never a wrong version. A `git tag --merged` probe would be more robust but is outside the plan. Spec question, non-blocking. Decision logged.
3. `version.py:75`, nearest vs highest tag. Rejected as a defect. When a release tag is on HEAD, `describe` now uses the highest, the same as `next`; that is the point of this task. Without a tag on HEAD, `describe` reports distance from the nearest tag, which is the intended meaning. On a hotfix branch it may differ from `next`'s highest-overall rule. That was already the case before this task and is outside its criteria.
4. `test_version_helper_failures.py:41`, the fake matches exact argument order. Confirmed as a nit. If the probe changes, the fake won't match, and the assertion message (for example "dubious ownership" not in stderr) gives no hint of why. Non-blocking.
5. `test_version_helper_failures.py:14`, the fake PATH is `{folder}:/usr/bin:/bin`. Confirmed as a nit. It drops the real PATH, but the fake `exec`s the absolute `GIT` path and the script is launched by an absolute interpreter path. It passes here. It could fail only on a system with no `/bin/sh` or `/usr/bin`, which is unrealistic. Non-blocking.

## Issues

All non-blocking.

1. Low. `No commits yet.` is shown for any `rev-parse --short=7 HEAD` failure (finding 1). It is the plan's wording. It is not blocking because it only affects a rare repository error message, and the exit code is correct.
2. Low. The test fake's argument matching is brittle and its PATH is hard-coded (findings 4 and 5). It is not blocking because the tests pass reliably and a failure would show up in CI.
3. Low. No test covers the branch where `git describe` succeeds but its output doesn't match `DESCRIBED`. It is not blocking because it is an unreachable-in-practice defensive branch that fails closed.

## Test Coverage Review

- Each new behaviour has a test that would fail without the change. Reverting the describe fallback logic fails the "boom" test. Reverting the `--git-dir` handling fails the dubious-ownership tests. Reverting the highest-tag logic fails the 0.9.0/0.10.0 test, in at least one creation order.
- The two previously untested messages are now covered.
- The no-tag fallback and the not-a-repository message remain covered by AT-065.
- The full suite passes (2029 passed).

## Follow-ups

Candidate follow-up task, "Tidy the version helper's edge handling":
- Only report `No commits yet.` when git says HEAD is unborn, and otherwise show git's message.
- Make the test fakes less brittle: build PATH from the real PATH, and match on a single argument.
- Add a test for the describe-succeeds-but-unparseable branch.
