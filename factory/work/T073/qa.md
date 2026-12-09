# QA Review — T073: Work out versions with one helper script

Run: RUN-2026-12-09-T073-QA
Base commit: 629cb69b51710a839234741593ab0e3d2330bdd3

## Verdict

Pass With Minor Issues

No blocking issues. `factory/validate all` was re-run and passes (lint, typecheck, test: 2022 passed, 48 skipped, 12 deselected). The missing executable bit and the broad `describe` fallback are non-blocking.

## Acceptance Criteria Review

- Skip markers removed, nothing else changed in the acceptance file: met. The diff of `tests/acceptance/test_f64_version_helper.py` shows only 14 deleted `@pytest.mark.skip` lines. The plan said 15, and the build record notes the file has 14. `factory/backlog/acceptance.toml` flips AT-065 to `enabled = true`.
- `describe` on a tagged HEAD, N commits after a tag, with no tag, and ignoring a tag on another branch: met. `_describe` in `deploy/release/version.py` uses `git describe --long --match` plus `--exclude` for non-release tags. The count is 0 → `X.Y.Z`, otherwise `X.Y.(Z+1).devN+g<sha>`. The no-tag fallback is `0.0.0+g<sha7>`. Covered by the first five describe tests.
- `next` takes the highest tag by integer tuple (`max` over tuples), gives `0.1.0` with no release tag, and exits 1 with `HEAD is already released as vX.Y.Z.` and empty stdout when HEAD is tagged: met. The "already released" check runs before the bump.
- Only `v<n>.<n>.<n>` tags count (`fullmatch`, ASCII digits): met in both commands.
- Usage errors exit 2 with usage on stderr and nothing on stdout (argparse subparsers with `required=True`, `--bump` with choices): met.
- Outside a repo, exit 1 with `Not a git repository.`: met.
- stdout is empty on every failure path: met. All failures go through `_fail`, which prints to stderr.
- Stdlib only, Python 3.11 syntax: met. Imports are `argparse`, `re`, `subprocess` and `sys`; the type alias is a plain assignment. The AST test passes. The build record reports `mypy --strict deploy/release/version.py` clean. I did not re-run it, because the allowed commands don't include it. The code is fully annotated, and `factory/validate typecheck` and lint pass.
- hatch-vcs parity: the test ran and passed in the build record's run. In my `factory/validate all` run the whole suite passed.

## Correctness Pass Findings

1. `describe` falls back to `0.0.0+g<sha>` on any `git describe` failure (line 62-68). Confirmed, but non-blocking.
   - The plan specified the fallback only when no tag is reachable, so this is a small deviation.
   - A shallow clone or a checkout without tags fetched would give a wrong but plausible version.
   - Normal use is unaffected, and nothing calls the script yet (M15 wires it in).
   - Reported as a Medium non-blocking issue and put in the follow-up.
2. Argv growth with one `--exclude` per non-release tag: confirmed in principle, rejected as a defect. The plan's Risks section accepts it. E2BIG needs tens of thousands of non-release tags. Low.
3. `describe` and `next` can disagree when several release tags sit on HEAD: confirmed, non-blocking. In practice `next` refuses in that case. `describe` follows git's pick of the tag, and `next` names the highest. The result is only a different tag name in the output. Low; a one-line fix is to take the max in `describe`.
4. Any `rev-parse` failure reported as "Not a git repository.": confirmed, non-blocking. Dubious ownership is an edge case. The message is the one the PRD requires for the normal case. Low.
5. `FileNotFoundError` is caught only around the first `_git` call: not a defect. That call always runs first, so a missing git is caught there. The "git is not installed." and "No commits yet." paths are untested (the PRD is silent on both; the plan chose exit 1). Low, a coverage gap.
6. Leading zeros such as `v01.2.3` accepted: rejected as a defect. The plan and PRD define a release tag as `v` plus three dot-separated numbers, and the specified regex `\d+` matches it. `git describe --match` also accepts it. Low.

## Issues

Non-blocking:

- Medium: `describe` hides git failures behind the `0.0.0+g<sha>` fallback (finding 1). It doesn't block: it is outside normal use, and the plan's own wording allows the fallback for the no-tag case.
- Low: the file is committed with mode 100644, not executable (`git show --summary` confirms `create mode 100644`). It doesn't block because every consumer in ADR-027 calls `python3 deploy/release/version.py ...`, and the tests run it as `python script`. The plan wanted `chmod +x`, which is a small deviation. The repo's convention (T067 and T069) is `git add --chmod=+x <file>`, which would fix it.
- Low: findings 2, 3 and 4 above.
- Low: the untested "git is not installed." and "No commits yet." paths (finding 5).

Follow-ups, as one candidate task: "Harden version.py". Fall back to `0.0.0` only when git reports "No names found" and otherwise print git's stderr and exit 1. Make `describe` use the highest release tag on HEAD. Report rev-parse failures that aren't "not a git repository" with git's own message. Add tests for the missing-git and no-commits paths. Set the executable bit with `git add --chmod=+x`.

No spec question arises, so no decision was recorded.

## Test Coverage Review

- Each acceptance criterion has an acceptance test that fails without the change: describe on a tag, after commits, with no tag, on a tag in another branch, and ignoring non-release tags. For `next`: the bumps, no tag, version order not date order, ignored tags, and the already-released exit. Also usage exits, not-a-repo, the stdlib-only AST check, and hatch-vcs parity.
- Tests use real throwaway git repos, with no internal-interface subclasses or stand-ins, so the D-044 rule does not apply.
- Gaps: the missing-git and no-commits paths and the shallow-clone case have no tests. These are non-blocking, as above.
- Contract of earlier tests: the diff of the acceptance file removes only skip markers, and no assertions changed. No `.github/workflows/` changes, and no mockup screens are involved.
