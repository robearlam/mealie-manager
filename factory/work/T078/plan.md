# Task Plan — T078: Say how to release in the README

Task: T078
Run: RUN-2026-12-10-T078-PLAN
Date: 2026-12-10

## Goal

`README.md` tells a maintainer how to make a release (version numbers, the manual Release workflow,
the tags it publishes, how to pin one, how to see what is running), and its "Published image" text
says images are published only by releases. This is documentation plus turning on AT-069; no code,
workflow or script changes.

## Acceptance Criteria

- AT-069 (`tests/acceptance/test_f68_readme_releases.py`, four tests) is enabled by deleting the four
  `@pytest.mark.skip(reason="pending: F68 README releases")` lines and nothing else, and passes.
  Once the markers go, `import pytest` is unused and ruff would fail, so Build removes that import
  too (the only other edit, forced by lint).
- `## Releases` is the heading immediately after `## Deploying` (before `## Allow-listed sites`),
  and its body contains `Release`, `minor`, `patch`, `major`, `/healthz`, `latest`, `X.Y.Z`, `X.Y`,
  `vX.Y.Z`, `footer`, and the exact string
  `deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0`.
- The section says: tags are `vX.Y.Z`; `minor` for features, `patch` for fixes, `major` for breaking
  changes; how to run it (Actions, Release, Run workflow, choose the bump, optional dry run first);
  it is refused when CI on `main` is not green (and when not run from `main`); the tags you get
  (`X.Y.Z`, `X.Y`, `latest`); the pin command; the version is shown in the page footer and in the
  `/healthz` reply; the first release (`bump: minor` with no tags) makes `v0.1.0`, and until then
  `latest` is the stale increment 11 image.
- `### Published image` says images are published only by releases, and still contains `latest`,
  `sha-`, `docker login ghcr.io` and `read:packages` (AT-063 passes). The statement that CI
  publishes, and that `latest` is the `main` branch, is removed or corrected.
- Every other section is byte-for-byte unchanged, and the three subsections of Deploying stay in
  order (`Published image`, `Docker host`, `Proxmox VE LXC`).
- Every command, input name and tag matches `.github/workflows/release.yml`, `deploy/docker/deploy.sh`
  and `deploy/proxmox/create-lxc.sh` as they are now.
- `factory/validate all` passes.

## Design

Documentation only; no UI, route, data or CLI change.

Constraint from the tests: they split on lines starting `## ` and `### `, so no line inside a code
block may start that way. `Releases` must be a `##` heading with no `###` needed (avoid `###` inside
it to keep things simple).

`## Releases` content, in order:

1. Version numbers: a release is a git tag `vX.Y.Z`; the app's version comes from the tag. `minor`
   for features, `patch` for fixes, `major` for breaking changes. Nothing commits a version.
2. Making a release: Actions tab, Release, Run workflow, choose `bump` (default `minor`), optionally
   tick `dry_run` first (works out the version and builds the image, pushes and tags nothing; the
   run summary says `Dry run: would release vX.Y.Z.`). It runs from `main` only and is refused
   unless the `validate` and `docker` CI checks passed on that commit. A real run pushes the image,
   tags `vX.Y.Z` and creates a GitHub Release with generated notes.
3. First release: with no tags, `bump: minor` makes `v0.1.0`; until then `latest` is the stale
   increment 11 image.
4. Tags you get: `X.Y.Z`, `X.Y` and `latest` (list). Pin with a fenced block:
   `deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0`.
5. What is running: the page footer reads "Mealie Manager <version>" and `/healthz` returns
   `{"status": "ok", "version": "<version>"}`; the `curl` form `curl http://localhost:8000/healthz`
   may be shown.

`### Published image` rewrite: "Images are published only by a release (see Releases below), not by
merges to `main`." Tag list becomes: `X.Y.Z` and `X.Y` (that release), `latest` (the newest release),
and `sha-<commit>` (older images from before releases remain; releases do not add new ones). Keep
the login paragraph and the code block unchanged.

## Approach

Edit `README.md` with two Edit calls: replace the tag list and intro sentence in `### Published
image`, and insert `## Releases` between the end of `### Proxmox VE LXC` (after the "Two limits"
list) and `## Allow-listed sites`. Then delete the four skip markers (and the now-unused
`import pytest`) in the AT-069 test file. Check wording against `release.yml` (inputs `bump`,
`dry_run`; tags `version`, `minor`, `latest`; refusal messages) rather than from memory. Keep the
README's existing plain style and 100-column wrap.

Files: `README.md`, `tests/acceptance/test_f68_readme_releases.py`.

## Slices

1. Rewrite `### Published image` (releases only; keep `latest`, `sha-`, login, `read:packages`).
2. Add `## Releases` after `## Deploying`.
3. Enable the four AT-069 tests (remove markers and the unused `pytest` import).
4. Run `factory/validate all`; re-read the new text against `release.yml` and both scripts.

## Test Plan

- AC1-AC3 (Releases heading order and words, tags and pin command, Published image words, other
  sections present): the four tests in `test_f68_readme_releases.py`.
- AT-063 and "existing sections stay": `tests/acceptance/test_f62_readme_deploying.py` unchanged
  and passing.
- Accuracy against workflow and scripts: Build's manual check, plus existing release/deploy tests
  (`test_f65_release_workflow.py`, `test_f60_docker_deploy.py`) unaffected.
- Lint/format/typecheck/test via `factory/validate all`.

## Risks

- A fenced-code line starting `## ` or `### ` would break the section splitting; none is planned.
- The pin command must appear on one line exactly as the test string (no wrapping with `\`).
- Prose wrapped mid-phrase could break substring checks (`X.Y.Z`, `/healthz`); keep these tokens
  inside one line.
- Docs could drift from `release.yml`; mitigated by checking input and tag names against it.

## Decisions

- Remove the unused `import pytest` along with the skip markers — ruff would otherwise fail
  `factory/validate lint`, and the task's "markers removed and nothing else" cannot hold literally.
- Describe `sha-<commit>` tags as older images only — `release.yml` no longer produces them, but
  AT-063 requires the word `sha-` to stay (ADR-027 says older ones remain).
- Mention that releases run from `main` only and need `validate` and `docker` green — taken from
  `release.yml`; the task says "refused while CI on main is red".
- Use one `## Releases` section with no `###` subsections — keeps the test splitting simple.
