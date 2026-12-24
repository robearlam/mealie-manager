# Task Plan — T082: Document the installer and add the MIT licence

Task: T082
Run: RUN-2026-12-24-T082-PLAN
Date: 2026-12-24

## Goal

A user can install Mealie Manager on Proxmox VE with one command from the README, and knows how to update and back it up. The README no longer asks for a registry login, and the repository carries an MIT `LICENSE` (PRD 013 change 2, features 4 and 5).

## Acceptance Criteria

1. AT-074: the five tests in `tests/acceptance/test_f73_readme_proxmox.py` are enabled and pass.
2. AT-075: the test in `tests/acceptance/test_f74_licence.py` is enabled and passes.
3. "Proxmox VE LXC" contains the exact line `bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"`, run as root on the Proxmox host.
4. The section gives the defaults from `ct/mealie-manager.sh` (unprivileged Debian 13, 2 CPU cores, 2048 MB, 6 GB, hostname `mealie-manager`, DHCP, amd64), and the folders and port from `install/mealie-manager-install.sh` (`/opt/mealie-manager`, `/var/lib/mealie-manager`, `/etc/mealie-manager/env`, `6325`).
5. It covers `update`, backup, setting the admin password straight away, an HTTPS reverse proxy beyond the home network, the community scripts' install statistics, and Mealie's network address (`http://192.168.1.40:9000`, not `http://mealie:9000`).
6. The `## Deploying` introduction says only the Docker host script needs a checkout.
7. The README contains no `docker login ghcr.io`, `read:packages` or `create-lxc.sh`.
8. The only line in the README containing `8000` is the existing upgrade note in "Docker host".
9. `LICENSE` at the repository root is the standard MIT text with `Copyright (c) 2026 robearlam`.
10. No heading is added, renamed or moved, no other README section changes, and no script changes.
11. `test_f62_existing_sections_stay` and the three remaining tests in `test_f68_readme_releases.py` pass unchanged.
12. `factory/validate all` passes.

## Design

No UI, route, data model or CLI change. The only outputs are `README.md` text and a new `LICENSE` file.

### README: `## Deploying` introduction

Replace the three lines under the heading with:

```
There are three ways to run Mealie Manager: pull the published image yourself, use the Docker host
script, or install it in a Proxmox VE LXC with one command. Only the Docker host script needs a
checkout of this repository.
```

### README: `### Published image`

Delete the paragraph starting "While the package is private" (both lines) and the `docker login ghcr.io -u <github-user>` line. The code block keeps only `docker pull ghcr.io/robearlam/mealie-manager:latest`. Everything else in the subsection stays.

### README: `### Proxmox VE LXC`

Replace everything from the heading (which stays) up to `## Releases` with the text below. Do not rewrap it: the tests match phrases such as `2 CPU cores`, `2048 MB`, `6 GB` and `admin password` on one line.

````markdown
Paste this into the Proxmox VE host's shell, as root:

```
bash -c "$(curl -fsSL https://raw.githubusercontent.com/robearlam/mealie-manager/main/ct/mealie-manager.sh)"
```

It asks the Proxmox community scripts' usual questions (default or advanced settings), creates a
container, installs the latest release in it without Docker, and ends by printing the app's URL,
`http://<container-ip>:6325`.

The default container is unprivileged Debian 13 (amd64) with 2 CPU cores, 2048 MB of memory and a
6 GB disk, hostname `mealie-manager`, using DHCP. Advanced settings change these, including a static
IP.

Open the URL and set the admin password straight away: until it is set, whoever opens the app first
chooses it. The app serves plain HTTP, so put an HTTPS reverse proxy in front of it for anything
beyond your home network.

For the Mealie URL, enter Mealie's own network address, for example `http://192.168.1.40:9000`.
`http://mealie:9000` only works inside Docker Compose.

The community scripts may offer to send install statistics to their own project. Mealie Manager
itself sends none.

The program is in `/opt/mealie-manager` and runs as the `mealie-manager` systemd service. The data
is in `/var/lib/mealie-manager`, and the secret key and time zone are in `/etc/mealie-manager/env`.

To update to the latest release, run this inside the container:

```
update
```

The `update` command changes nothing if you already have the latest release. Otherwise it stops the
service, copies the database to `/var/lib/mealie-manager/mealie-manager.db.backup` (only the latest
copy is kept) and installs the new release. If that release does not build or start, the previous
version and database are put back. The env file is never changed. If an update is interrupted, the
next `update` first restores the previous version and database, so anything entered since the
interruption is lost.

To back up, use Proxmox's own container backup, or copy `/etc/mealie-manager/env` together with
`/var/lib/mealie-manager` (stop the service first with `systemctl stop mealie-manager`, then start
it again). The key is needed to read the stored API keys.
````

### `LICENSE`

New file, plain text, no leading blank line:

```
MIT License

Copyright (c) 2026 robearlam

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Approach

Edit the two affected parts of `README.md` in place, add `LICENSE`, enable the pending tests and delete the three superseded ones. The content follows ADR-028 and the two installer scripts as they exist.

Files:

- `README.md`
- `LICENSE` (new)
- `tests/acceptance/test_f73_readme_proxmox.py`: remove the five skip markers and the then-unused `import pytest`
- `tests/acceptance/test_f74_licence.py`: remove the skip marker and the then-unused `import pytest`
- `tests/acceptance/test_f62_readme_deploying.py`: delete `test_f62_deploying_follows_docker_compose_and_names_the_three_ways` and `test_f62_deploying_has_the_three_subsections`
- `tests/acceptance/test_f68_readme_releases.py`: delete `test_f68_published_image_says_only_releases_publish`

## Slices

1. Add `LICENSE` and enable `test_f74_licence.py`.
2. Make the three README edits, enable `test_f73_readme_proxmox.py` and delete the three superseded tests. These go together, because the old and new tests contradict each other.
3. Run `factory/validate all`.

## Test Plan

| Criteria | Proof |
|---|---|
| 1, 3, 7, 8 | `test_f73_readme_proxmox.py` |
| 2, 9 | `test_f74_licence.py`; QA reads `LICENSE` against the standard MIT text |
| 4, 5 | `test_f73_proxmox_section_covers_the_installer`; QA compares values and update behaviour with `ct/mealie-manager.sh` and `install/mealie-manager-install.sh` |
| 6 | `test_f73_only_the_docker_host_script_needs_a_checkout` |
| 10 | QA reads the diff |
| 11 | `test_f62_existing_sections_stay`, the rest of `test_f68_readme_releases.py` |
| 12 | `factory/validate all` (also covers `tests/unit/test_packaging.py` and `test_f69_default_port.py`, which read the README) |

No new tests: the acceptance tests already cover the task.

## Risks

- The install command answers 404 until the maintainer makes the repository public and publishes a release, and `docker pull` without login needs the package public too (ADR-028, PRD 013 Environment). The README describes that end state.
- The installer and the update have not been confirmed on real Proxmox. The README text follows the scripts as written.

## Decisions

- The README warns that an interrupted update is restored by the next `update`, losing anything entered since. This is what `update_script` does, and it was recorded as a follow-up for T082.
- The backup-by-copy instruction says to stop the service first, because copying a SQLite database in use can give an inconsistent file.
- The now-unused `import pytest` is removed together with the skip markers, because ruff would otherwise fail.
- The README does not mention that the repository must be public with a release: that is a one-time maintainer step which would be stale once done.
