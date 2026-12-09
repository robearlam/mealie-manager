# T078 — Say how to release in the README
Epic: E30
Milestone: M15
Depends on: T075, T076, T077
Size: S
Priority: 50
Acceptance tests: AT-069

## Summary

`README.md` gains a `## Releases` section after `## Deploying`, and the "Published image" text says
only releases publish (PRD 012 feature 4).

## Scope

In scope:

- `## Releases` covering version numbers (`vX.Y.Z` tags; `minor` for features, `patch` for fixes,
  `major` for breaking changes), making a release (Actions, Release, Run workflow, choose the bump,
  optional dry run first, refused while CI on `main` is red), the tags you get (`X.Y.Z`, `X.Y`,
  `latest`) with the pin command `deploy/docker/deploy.sh --image
  ghcr.io/robearlam/mealie-manager:0.2.0`, and seeing what is running (page footer and `/healthz`).
- In `### Published image`, say images are published only by releases. Keep `latest`, `sha-`,
  `docker login ghcr.io` and `read:packages`, so AT-063 still passes.
- Turning on AT-069.

Out of scope: any other README section; the workflow and scripts; making the first release.

## Acceptance Criteria

- [ ] AT-069 is enabled (markers removed and nothing else changed) and passes.
- [ ] `## Releases` follows `## Deploying` and mentions `Release`, `minor`, `patch` and `/healthz`.
- [ ] Every other section is unchanged, and AT-063 passes.
- [ ] Every command and input named matches `release.yml` and the two scripts as they are now.
- [ ] `factory/validate all` passes.

## Notes

The tests split the file on lines starting `## ` and `### `, so do not start a line in a code block
that way. Mention that the first release (`bump: minor` with no tags) makes `v0.1.0`, and that
until then `latest` is the stale increment 11 image.
