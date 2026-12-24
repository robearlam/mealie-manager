# T079 notes

## Correctness pass
3 findings; QA confirmed all as fact, none blocking (see qa.md).

## Release
Publish a release that includes this change before running `deploy/docker/deploy.sh` with the
default image on an existing host. Published images listen on 8000, so the script would replace a
working container with an unreachable one. `--build` works meanwhile.

## Not verified
The Docker image was not built or started locally; CI's `docker` job does that.

## Orchestration slips
I dispatched QA with the wrong artifact path (`review.md`) and on `opus` rather than the
`next.model` value. QA also wrote `qa.md`, the real artifact. The identical `review.md` is still
there because `rm` was denied; it is safe to delete.

## Follow-ups
- Make the port change safer on upgrade: say in "Docker host" that the script needs an image from
  this change or later (without adding a second README line with 8000), consider checking the
  image's exposed port before removing the old container (needs a new decision), and assert the
  `--port` help text.
