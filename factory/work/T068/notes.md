# T068 notes

- Correctness pass: 3 findings; QA confirmed all as non-blocking (Medium: no concurrency group;
  Low: `sha-` tag can be overwritten; Low: non-semver `v*` tag publishes no version tag).
- Not verified: the publish has never run, and whether the Git credential may push workflow files
  is unknown. If the push is rejected for that, park for the human.
- After merge, check by hand: the Image workflow succeeds and
  `ghcr.io/robearlam/mealie-manager:latest` appears.

## Follow-ups

- Add a concurrency group to `image.yml` so `latest` stays on the newest `main` build. Trade-off:
  a run overtaken while queued publishes no `sha-` image, and re-running an old run can still move
  `latest` back.
