# T082 — Document the installer and add the MIT licence
Epic: E33
Milestone: M16
Depends on: T079, T081
Size: S
Priority: 40
Acceptance tests: AT-074, AT-075

## Summary

The README tells a user how to install, update and back up with the new installer, drops the registry
login, and the repository has an MIT `LICENSE` (PRD 013 change 2, features 4 and 5).

## Scope

In scope:
- "Proxmox VE LXC": the exact one-line command, the default container size, where the program, data
  and secret key live, `update`, backup, setting the admin password straight away, an HTTPS reverse
  proxy beyond the home network, the community scripts' install statistics, and Mealie's own network
  address as the Mealie URL (for example `http://192.168.1.40:9000`).
- The `## Deploying` introduction: only the Docker host script needs a checkout.
- "Published image": remove the `docker login ghcr.io` and `read:packages` text.
- `LICENSE`: the standard MIT text with `Copyright (c) 2026 robearlam`.
- Remove the superseded tests only: the first two tests of `test_f62_readme_deploying.py` and
  `test_f68_published_image_says_only_releases_publish` from `test_f68_readme_releases.py`.

Out of scope: other README sections, headings added or renamed, script changes.

## Acceptance Criteria

- [ ] AT-074 and AT-075 are enabled and pass.
- [ ] The folders and port in the README match `install/mealie-manager-install.sh`.
- [ ] The only mention of 8000 in the README is the upgrade note in "Docker host".
- [ ] `test_f62_existing_sections_stay` and the other three tests in `test_f68_readme_releases.py`
      pass unchanged.
- [ ] `factory/validate all` passes.

## Notes
