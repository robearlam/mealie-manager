# T071 — Say how to deploy in the README
Epic: E28
Milestone: M13
Depends on: T069, T070
Size: S
Priority: 30
Acceptance tests: AT-063

## Summary

`README.md` gains a `## Deploying` section covering the published image, the Docker host script and
the Proxmox LXC script (PRD 011 feature 4).

## Scope

In scope: the new section in `README.md`, placed after `## Running with Docker Compose`, and turning
on AT-063.

Out of scope: changing the text of any existing README section; scripts, workflows or code; making
the GHCR package public; a release process.

## Acceptance Criteria

- [ ] AT-063 is enabled and passes.
- [ ] `## Deploying` has exactly the subsections `### Published image`, `### Docker host` and
      `### Proxmox VE LXC`, and every existing section is unchanged.
- [ ] Published image: the tags (`latest`, `sha-<commit>`, `X.Y.Z`, `X.Y`), and that pulling needs
      `docker login ghcr.io` with a token that has `read:packages` while the package is private.
- [ ] Docker host: the usage, a first-run and an upgrade example, and where the secret key lives. It
      says to upgrade with the same options as the first run, and that the default env file is
      `mealie-manager.env` in the current folder, so a run from another folder creates a new key and
      the stored API keys can no longer be read.
- [ ] Proxmox VE LXC: the usage, with create, static IP and update examples; that it is run as root
      from a checkout on the host and deploys the committed `HEAD`; and how to back up (the CT, or
      `/etc/mealie-manager/env` with `/var/lib/mealie-manager`).
- [ ] Every option and command shown matches the two scripts as they are in the checkout.
- [ ] `factory/validate all` passes.

## Notes

Two limits from ADR-026 are worth a line each in the Proxmox subsection: `--update` does not upgrade
uv inside the container, and a failed update can leave the service stopped until the update is run
again.

AT-063 splits the file on lines starting `## ` and `### `, so do not start a line in a code block that
way.
