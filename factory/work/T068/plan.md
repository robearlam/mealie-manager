# Task Plan — T068: Publish the image to GHCR from CI

Task: T068
Run: RUN-2026-12-09-T068-PLAN
Date: 2026-12-09

## Goal

A push to `main` or a `v*` tag builds the existing `Dockerfile` for amd64 and arm64 and pushes it to
`ghcr.io/robearlam/mealie-manager`, so a Docker host can pull a ready-made image instead of building
it (PRD 011 feature 1, ADR-026 "Image workflow").

## Acceptance Criteria

1. `.github/workflows/image.yml` exists as a workflow separate from `ci.yml`.
2. Its only trigger is `push`, with `branches: [main]` and `tags: ["v*"]`. There is no
   `pull_request` or other trigger.
3. Permissions are exactly `contents: read` and `packages: write`. It logs in to `ghcr.io` with
   `secrets.GITHUB_TOKEN`, and the file names no other secret.
4. The image name is `ghcr.io/robearlam/mealie-manager`, the platforms are exactly
   `linux/amd64,linux/arm64`, `push` is `true`, and it builds the checked-out `Dockerfile`.
5. Tags and labels both come from `docker/metadata-action`, with `flavor: latest=false` and the four
   ADR-026 tag rules. So `main` gets `latest` and `sha-<7>`, and a tag `vX.Y.Z` gets `X.Y.Z`, `X.Y`
   and `sha-<7>` without moving `latest`.
6. The six actions are used once each at `actions/checkout@v4`, `docker/setup-qemu-action@v3`,
   `docker/setup-buildx-action@v3`, `docker/login-action@v3`, `docker/metadata-action@v5` and
   `docker/build-push-action@v6`.
7. `ci.yml`, `Dockerfile` and `docker-compose.yml` are unchanged.
8. The Build record says the publish itself was not run, and is checked by hand after the merge
   (the image appears at `ghcr.io/robearlam/mealie-manager:latest`).
9. `factory/validate all` passes.

PRD acceptance tests turned on: AT-060 (`tests/acceptance/test_f59_image_workflow.py`, five tests).

## Design

No UI, route, data model or app change. The only deliverable is this workflow file:

```yaml
name: Image

# Publishes the image to GHCR (ADR-026). Pull requests are covered by ci.yml's docker job.
on:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read
  packages: write

jobs:
  publish:
    name: publish
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-qemu-action@v3
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}
      - id: meta
        uses: docker/metadata-action@v5
        with:
          images: ghcr.io/robearlam/mealie-manager
          flavor: latest=false
          tags: |
            type=raw,value=latest,enable={{is_default_branch}}
            type=sha,prefix=sha-,format=short
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
      - uses: docker/build-push-action@v6
        with:
          context: .
          platforms: linux/amd64,linux/arm64
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
```

The three OCI labels the PRD names (`source`, `revision`, `version`) are among the action's default
labels, so none is written by hand. The version label is `latest` on `main` and `X.Y.Z` on a tag.

## Approach

Add one file, `.github/workflows/image.yml`, with the content above, using the Write tool. It follows
ADR-026 and the pinning style of `ci.yml`. Then turn AT-060 on.

Files affected:

- `.github/workflows/image.yml` (new)
- `tests/acceptance/test_f59_image_workflow.py`: delete the five `@pytest.mark.skip` lines and
  nothing else. `import pytest` then becomes unused; if lint reports it, removing that one import is
  the only other edit allowed.
- `factory/backlog/acceptance.toml`: set `enabled = true` on AT-060.

No new dependency. The test's `yaml` import comes from the already locked `uvicorn[standard]`.
`shellcheck-py` is not needed for this task.

If the factory guard refuses the write under `.github/`, park the task for the human, naming the file
and giving its full content from Design. Do not write it elsewhere and move it in, and do not get
round the guard any other way (ADR-026). The same applies if the push is rejected because the Git
credential may not change workflow files.

## Slices

1. Delete the five skip markers (and the then-unused `import pytest`), and run
   `uv run pytest tests/acceptance/test_f59_image_workflow.py` to see the tests fail on the missing
   file.
2. Write `.github/workflows/image.yml`; the same run passes.
3. Enable AT-060 in `acceptance.toml`, run `factory/validate all`, and record that the publish was
   not run.

## Test Plan

| Criterion | Proof |
|---|---|
| 1, 2 | `test_f59_runs_on_pushes_to_main_and_version_tags_only` |
| 3 | `test_f59_may_write_packages_and_logs_in_with_the_built_in_token` |
| 4 | `test_f59_builds_and_pushes_the_named_image_for_both_platforms`; QA reads `context: .` |
| 5 | `test_f59_tags_latest_on_main_short_sha_and_semver_on_tags`, plus the labels assertion in the build test |
| 6 | `test_f59_pins_every_action_to_its_major_version` |
| 7 | QA checks the diff touches none of the three files; `tests/unit/test_packaging.py` still passes |
| 8 | QA reads the Build record |
| 9 | `factory/validate all` |

No new unit or integration tests: the acceptance file is the PRD's check of this file.

## Risks

- The tests parse the file but cannot run it. A registry permission or arm64 build problem shows only
  on the first real run after the merge.
- The arm64 build runs under QEMU, so it is slow.
- `image.yml` does not wait for `ci.yml`, so a failing commit can be published (accepted in ADR-026).
- Two quick pushes to `main` can finish out of order and leave `latest` on the older one. A re-run of
  the newer workflow fixes it.
- A `v*` tag that is not a version number (for example `vnext`) publishes only the `sha-` tag.
- The package starts private; changing its visibility is out of scope.

## Decisions

- The build step sets `context: .`, because `build-push-action`'s default is a Git context that
  ignores the checkout; this builds the same files as `ci.yml`'s `docker build .`.
- Permissions are declared once, at workflow level, with a single job `publish`: the PRD words them
  as the workflow's, and there is nothing to split.
- The GHCR login's username is `github.actor`: the usual pairing with `GITHUB_TOKEN`, and no extra
  secret.
- No concurrency group, build cache or provenance setting: neither the PRD nor ADR-026 asks, and the
  actions' defaults are enough.
