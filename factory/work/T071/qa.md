# QA Review — T071: Say how to deploy in the README

Run: RUN-2026-12-09-T071-QA
Base: 31662d96c9e0ead69308499afcf1b3b9a60729f1

## Verdict

Pass With Minor Issues

## Acceptance Criteria Review

1. AT-063 enabled: PASS. The diff to `tests/acceptance/test_f62_readme_deploying.py` removes the three skip markers and the `import pytest` they left unused. No assertion changed. `factory/validate all` passes (1990 passed, 21 skipped, 12 deselected). `factory/backlog/acceptance.toml` now has AT-063 `enabled = true`. Build said T069 did the same, and the plan says to follow that precedent. I did not diff T069's change myself, so I am relying on Build's statement.
2. `## Deploying` position and required strings: PASS. It sits after `### Bind mounts` and before `## Allow-listed sites`. It contains `deploy/docker/deploy.sh`, `deploy/proxmox/create-lxc.sh` and `ghcr.io/robearlam/mealie-manager`.
3. Subsections and existing sections: PASS. The three subsections are `### Published image`, `### Docker host` and `### Proxmox VE LXC`, in that order. The `README.md` diff is a single 106-line addition hunk with no removed lines.
4. Published image: PASS. It lists `latest`, `sha-<commit>`, and `X.Y.Z` and `X.Y`. It says "While the package is private" and names `docker login ghcr.io` with `read:packages`. The token is pasted at the prompt, not passed as an argument.
5. Docker host: PASS. It gives the usage line, a first-run example and an upgrade example, both with identical options. It says the secret key lives in the env file and that the default is `./mealie-manager.env`. It warns that a run from another folder creates a new key and the stored API keys can no longer be read. It names `MEALIE_MANAGER_SECRET_KEY` and `mealie-manager.env`.
6. Proxmox VE LXC: PASS. It gives the usage, a create example, a static IP example (`--ip` with `--gateway`) and `--update 105`. It says to run as root from a checkout on the host and that the committed `HEAD` is deployed. Backup covers the CT, or `/etc/mealie-manager/env` with `/var/lib/mealie-manager`. Both ADR-026 limits are there.
7. Options and defaults match the scripts: PASS, read against the code only. I compared the README text with `deploy/docker/deploy.sh` (lines 6-31, 82-104, 159-203) and `deploy/proxmox/create-lxc.sh` (lines 7-49, 121-139).
   - Both usage blocks are verbatim copies of the scripts' `usage()`, apart from the indent.
   - All defaults match.
   - The `--build` tag `mealie-manager:local` matches.
   - The env file is created at mode 0600 and the key is not printed.
   - A host-path volume is chowned to 10001 with sudo when not root.
   - `--update` conflicts with create options, and a static IP needs a prefix and `--gateway`.
   - The uncommitted-changes text matches `report_tree`.
   - I did not re-check `/opt/mealie-manager`, `/etc/mealie-manager/env`, `/var/lib/mealie-manager` and the unit name beyond the visible `unit_text`/`env_text`, which agree.
   - NOT RUN: `--help` and `--dry-run` examples. The sandbox denied `bash deploy/proxmox/create-lxc.sh --help`, and the Docker script needs `docker`. Criterion 7 therefore rests on reading the code, not on running the scripts.
8. No `## ` or `### ` lines inside code blocks: PASS. I read the diff and the three AT-063 tests pass.
9. `factory/validate all`: PASS. I reproduced it: lint, typecheck and test all pass.

## Correctness Pass Findings

1. README.md:90, intro says to run the scripts from a checkout, and the upgrade text says "pulls the image": confirmed, Low, non-blocking.
   - `deploy.sh` only needs a checkout for `--build`. The pull-versus-build wording is already covered in the same section by the `--build` sentence.
   - Nothing breaks: the example commands are correct as written.
2. README.md:108, first-run and upgrade examples are identical, and a `--build` upgrade needs a refreshed checkout: confirmed, Low, non-blocking.
   - The identical examples are what the plan and criterion 5 require ("same options").
   - The `git pull` hint is a wording suggestion only.
3. README.md:142, update example does not repeat that uncommitted or unpulled changes are excluded: partly confirmed, Low, non-blocking.
   - The Proxmox intro paragraph already says that the committed `HEAD` is deployed and that uncommitted changes are not included.
   - The update example says "the code in this checkout" and could say "committed `HEAD`".
4. `tests/acceptance/test_f62_readme_deploying.py:33`, the test checks only substrings and not that the documented defaults match the scripts: rejected as a defect.
   - AT-063 reproduces the PRD example, which asks for headings and strings.
   - The plan says criterion 7 is checked by hand and adds no new tests.
   - A drift test would be a new increment, not a gap in this one.

## Issues

No blocking issues.

Non-blocking:

- Low: README.md upgrade paragraph says the script "pulls the image". That is untrue with `--build`, which builds the checkout. Reason it does not block: the `--build` behaviour is documented a few lines above, and the default path is correct.
- Low: the README never says that a `--build` upgrade needs the checkout updated first (`git pull`). Reason it does not block: edge case outside the default flow, and the first sentence says to run from a checkout.
- Low: the Proxmox update example does not repeat the "committed `HEAD` only" caveat. Reason it does not block: the caveat is stated in the same subsection.
- Low: the intro sentence "Run the scripts from a checkout" is slightly broader than the Docker script needs. Reason it does not block: it is harmless, because the documented command path is relative to a checkout.

Spec question: none. No finding contradicts an acceptance criterion or a recorded decision, so I added no decision to the log.

## Test Coverage Review

- AT-063 (3 tests) covers criteria 1-3 and 8, and the required strings from criteria 4-6. They would fail without the section, because the heading and the strings are missing from the original README.
- Criteria 4-7 content accuracy is verified by hand only, as the plan allows. QA's `--help` and `--dry-run` reproduction was blocked by the sandbox, so I listed it as not run above.
- No new test defines its own stand-in of an internal interface.
- The earlier-increment test file touched by this task only lost its skip markers and the unused import. No assertion changed.
- `.github/workflows/` is untouched by this task.

## Follow-ups

Candidate follow-up task (optional): README wording polish for the Docker upgrade. Say "pulls the image, or rebuilds with `--build` after you update the checkout", and repeat "committed `HEAD`" in the Proxmox update example.
