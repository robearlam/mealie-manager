# T080 notes

- Correctness pass: 3 findings (1 important, 2 nit). QA: Pass With Minor Issues. 1 confirmed
  but latent (Medium, non-blocking), 2 deferred to T082, 3 confirmed (Low, non-blocking).
- Not verified: the `proxmox-install` CI job has never run (read its log on the PR); the installer
  is not confirmed on real Proxmox; shellcheck not run on `tests/ci/proxmox-install.sh`.
- T082 (README) should land before the next release or before the repository goes public.

## Follow-ups

- Harden the Proxmox installer CI and failure output (could ride with T081, which extends the same
  script): in `tests/ci/proxmox-install.sh` use a version no real release can have (e.g. `999.0.0`)
  and fail if the release shim was not used; in `install/mealie-manager-install.sh` print the last
  50 journal lines of the service before exiting on a health-check timeout.
