# Increment Plan — Increment 12

Date: 2026-12-09

## Overview <!-- required -->

Two milestones, as the change PRD's Delivery Milestones say: M14 (Version source: features 1 and 2
and change 1), then M15 (Release: feature 3, changes 2 to 4, then feature 4). The design is ADR-027.

M14 is two independent tasks. The app task goes first because it carries the one real risk, that
`hatch-vcs` and `uv.lock` work in a checkout with no tags; the helper has no dependency on it. M15
is planned when M14 finishes, because the scripts and the workflow call the helper.

## Acceptance Test Changes <!-- required -->

- **New:**
  - AT-064 (`test_f63_version_in_app.py`, M14, T072)
  - AT-065 (`test_f64_version_helper.py`, M14, T073)
  - AT-066 (`test_f65_release_workflow.py`, M15, task set when M15 is planned)
  - AT-067 (`test_f66_docker_build_version.py`, M15, task set when M15 is planned)
  - AT-068 (`test_f67_proxmox_version.py`, M15, task set when M15 is planned)
  - AT-069 (`test_f68_readme_releases.py`, M15, task set when M15 is planned)

  The script tests run against throwaway git repositories (`tests/acceptance/release_helpers.py`) and
  `FakeHost(real_git=True)`. A real Release run is a check by hand.
- **Superseded:**
  - AT-060 by AT-066: intake Behaviour Changes row "Publishing moves from every merge to a manual
    release (AT-060)". The M15 task deletes `image.yml` and `test_f59_image_workflow.py` together.
  - AT-061 by AT-067, for `test_f60_dry_run_build_builds_this_checkout` only: intake row
    "`deploy/docker/deploy.sh --build` labels its build with the version (AT-061)". The file also holds
    active tests, so the M15 task removes only that test.

## Tasks <!-- required -->

- T072 — Show the version from git tags in the app (M).
- T073 — Work out versions with one helper script (S).

M15 is planned when M14 finishes. Nothing is carried over.
