# Increment Plan — Increment 13

Date: 2026-12-24

## Overview

One milestone, M16 (one-command Proxmox installer), after M15. The change PRD has no Delivery
Milestones section. The pieces only make sense together: the README and the port change describe the
installer.

Order: T079 (port 6325) first, because the new unit's start command is checked against the
`Dockerfile`'s. Then T080 (install, the riskiest part, with its CI job), T081 (update and fallback)
and T082 (README and licence).

The install and update behaviour is proved only by the `proxmox-install` CI job, which pytest cannot
run; the pytest acceptance tests check the ct script against a fake `core/build.func` and read the
rest. A real Proxmox install is the maintainer's step.

## Acceptance Test Changes

- **New:** AT-070 (M16, T079), AT-071 and AT-073 (M16, T080), AT-072 (M16, T081), AT-074 and AT-075
  (M16, T082).
- **Superseded:**
  - AT-062 by AT-071 (Behaviour Changes: `create-lxc.sh` is deleted).
  - AT-068 by AT-071 (same row; the PRD names AT-068 with AT-062).
  - AT-063 by AT-074 (README row). `test_f62_existing_sections_stay` stays in its file.
  - AT-069 by AT-074 (registry login row). The other three tests stay in their file.
  - AT-067 by AT-070 (port row). The other three tests stay in their file.
  - AT-061 was already superseded by AT-067. Its `superseded_by` now names AT-070, because the
    factory requires the replacement to be active. Its two port tests are replaced by tests in
    AT-070 and removed by T079 (port row).

## Tasks

- T079 Make 6325 the default port (S).
- T080 Install on Proxmox with one command (L).
- T081 Update the container, falling back if it fails (M).
- T082 Document the installer and add the MIT licence (S).

Nothing is carried over.
