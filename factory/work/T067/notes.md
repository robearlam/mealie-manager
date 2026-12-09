# T067 notes

## File-mode block (resolved 2026-12-09)
- `deploy/docker/deploy.sh` was `100755` in `fac883f` but `0644` on disk, which parked Build twice.
  It is now executable on disk and clean. The REV3 Build pass (`4e7a942`) changed records only.
- Carry-forward for the Proxmox script (`deploy/proxmox/create-lxc.sh`): no allowlisted command sets
  the mode on disk, so a new executable script is likely to hit the same block.

## Review
- Correctness pass: 7 findings. QA: 4 confirmed Low (2, 3, 4, 7), 3 spec questions with decisions
  logged (1, 5, 6), none blocking. Verdict: Pass With Minor Issues.
- Not verified: a run against a real Docker daemon, or under bash 3.2 (judged by reading only).

## Follow-ups
- Harden `deploy.sh`: check the port, volume and env file before removing the old container; add
  `mealie-manager.env` to `.dockerignore`; warn when `--image` and `--build` are both given; trim
  the time zone read from `/etc/timezone`.
- README task: say that a re-run must repeat the first run's options and use the same env file.
- Needs a PRD change first: refuse to create a new secret key when the container already exists.
