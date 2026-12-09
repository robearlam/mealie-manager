# Increment Plan — Increment 11

Date: 2026-12-09

## Overview <!-- required -->

Two milestones, as the change PRD's Delivery Milestones say: M12 (Published image: features 1 and
2), then M13 (Proxmox LXC: feature 3, then feature 4). The design is ADR-026. The app does not
change.

The two M12 tasks are independent. The Docker script goes first, because the image workflow may be
refused by the factory guard (a write under `.github/`) and then waits for the human.

## Acceptance Test Changes <!-- required -->

- **New:**
  - AT-060 (`test_f59_image_workflow.py`, M12, T068)
  - AT-061 (`test_f60_docker_deploy.py`, M12, T067)
  - AT-062 (`test_f61_proxmox_lxc.py`, M13, task set when M13 is planned)
  - AT-063 (`test_f62_readme_deploying.py`, M13, task set when M13 is planned)

  The PRD's "unit tests" are registered as acceptance tests (ADR-026). They share
  `tests/fakes/fake_host.py` and `tests/acceptance/deploy_helpers.py`. The image appearing in GHCR
  and real Docker or Proxmox runs are checks by hand, not test functions.
- **Superseded:** None.

## Tasks <!-- required -->

- T067 — Deploy to a Docker host with one script (M).
- T068 — Publish the image to GHCR from CI (S).

M13 is planned when M12 finishes. Nothing is carried over.
