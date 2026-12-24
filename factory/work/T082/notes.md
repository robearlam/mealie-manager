# T082 notes

## Review
- Correctness pass: 6 findings, all passed to QA. QA: Pass With Minor Issues, none blocking (4 rejected; 1 and 5 confirmed in part; 2, 3, 6 confirmed).

## Not verified
- Installer and `update` not confirmed on real Proxmox.
- What GHCR serves as `latest` not checked.

## For the maintainer
- Publish a release containing the port 6325 change before or when the repo and package go public. `v0.1.0` listens on 8000, so `deploy/docker/deploy.sh` from `main` would probably fail its health check against it.

## Follow-ups
- README and licensing tidy-up: "Backup" section covers Proxmox paths (`/var/lib/mealie-manager`, `/etc/mealie-manager/env`); remove the stale "no tags yet" paragraph under "Releases"; add Proxmox VE to "Requirements"; add licence texts for the vendored fonts.
