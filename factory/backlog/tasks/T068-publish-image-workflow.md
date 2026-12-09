# T068 — Publish the image to GHCR from CI
Epic: E27
Milestone: M12
Depends on: None
Size: S
Priority: 90
Acceptance tests: AT-060

## Summary

A new workflow, `.github/workflows/image.yml`, builds the existing `Dockerfile` for amd64 and arm64
and pushes it to `ghcr.io/robearlam/mealie-manager` (PRD 011 feature 1, ADR-026).

## Scope

In scope:
- `.github/workflows/image.yml`, as ADR-026 "Image workflow" describes it.
- Turning on AT-060.

Out of scope: any change to `ci.yml`, `Dockerfile` or `docker-compose.yml`; a release process that
creates tags; making the package public; publishing anywhere else; the deploy scripts and README.

## Acceptance Criteria

- [ ] AT-060 is enabled and passes.
- [ ] The workflow runs on a push to `main` and on `v*` tags, not on pull requests.
- [ ] It logs in with `GITHUB_TOKEN` only, with `contents: read` and `packages: write`.
- [ ] The tags and the three OCI labels come from `docker/metadata-action`, with `latest=false` in
      `flavor` so a version tag never moves `latest`.
- [ ] The publish itself is reported as not run: it is checked by hand after the merge.
- [ ] `factory/validate all` passes.

## Notes

Write the file with the Write tool. If the factory guard refuses a write under `.github/`, park the
task for the human, naming the file and its content. Do not write it elsewhere and move it in, or
get round the guard any other way (ADR-026).

`shellcheck` and the deploy test helpers are not needed here. Pushing a workflow file needs a Git
credential allowed to change workflows.
