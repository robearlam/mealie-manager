# Build Record — T082: Document the installer and add the MIT licence

Task: T082
Run: RUN-2026-12-24-T082-BUILD

## Summary

- Added `LICENSE` with the standard MIT text, `Copyright (c) 2026 robearlam`.
- README: the `## Deploying` introduction says only the Docker host script needs a checkout; the
  registry login paragraph and command are gone from "Published image"; "Proxmox VE LXC" now
  describes the one-command installer, with the text given in the plan.
- Enabled the AT-074 and AT-075 tests and deleted the three superseded tests.
- Commit: `d2a4da5`. No script, CI, dependency or heading changes.
- Follow-up: the installer and update have not been confirmed on real Proxmox, and the install
  command and login-free `docker pull` work only once the repository and package are public with a
  release (plan, Risks).

## Files Changed

- `README.md`
- `LICENSE` (new)
- `factory/backlog/acceptance.toml`
- `tests/acceptance/test_f73_readme_proxmox.py`: removed the five skip markers and `import pytest`
- `tests/acceptance/test_f74_licence.py`: removed the skip marker and `import pytest`
- `tests/acceptance/test_f62_readme_deploying.py`: deleted
  `test_f62_deploying_follows_docker_compose_and_names_the_three_ways` and
  `test_f62_deploying_has_the_three_subsections`
- `tests/acceptance/test_f68_readme_releases.py`: deleted
  `test_f68_published_image_says_only_releases_publish`

## Validation Evidence

`factory/validate all`: PASS (3/3).

- lint (`ruff check`, `ruff format --check`): PASS, 278 files already formatted
- typecheck (`mypy`): PASS, no issues in 272 source files
- test (`pytest`): PASS, 2051 passed, 21 skipped, 12 deselected, 11 warnings. The skips shown
  include the contract tests, which need `MEALIE_TEST_URL`.

## Acceptance Tests Enabled

- AT-074: `tests/acceptance/test_f73_readme_proxmox.py` (five tests), `enabled = true`
- AT-075: `tests/acceptance/test_f74_licence.py` (one test), `enabled = true`
