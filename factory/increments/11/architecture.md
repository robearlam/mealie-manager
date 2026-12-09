# Architecture Review — Increment 11

Date: 2026-12-09

## Summary <!-- required -->

The application architecture holds: no app code, UI, route, schema, runtime dependency or app
environment variable changes. The existing decisions do not cover deployment beyond building the
`Dockerfile` by hand (ADR-001), so ADR-026 adds the published image, the Docker host script, the
native Proxmox LXC install and how these are tested.

For planning:

- Keep `.github/workflows/image.yml` and its test in their own task. The guard may refuse a write
  under `.github/`; if it does, that task parks for the human and nothing works around it.
- The two scripts must be committed with mode `100755`; the editor tools do not set it.
- `.gitignore` gains `mealie-manager.env` with the Docker script.
- `tests/unit/test_packaging.py` and `ci.yml` stay unchanged.

## ADR Changes <!-- required -->

- New: `factory/adr/ADR-026-deployment-image-and-install-scripts.md`, which amends ADR-001
  (shipping, dev dependencies) and ADR-003 (tests of deployment files).
- ADR-001 and ADR-003: their Status lines now name ADR-026. Nothing is superseded.

## Contract Impact <!-- required -->

ADR-026 changes no function, method, class, route or message of the app. The one file an earlier
active acceptance test reads that this change edits is `pyproject.toml`.

- `tests/acceptance/test_f58_env_ignore.py` — `pyproject.toml`: design keeps it working — only the dev dependency group gains `shellcheck-py`; `addopts` is not touched.

## Stack Changes <!-- required -->

None to `factory/stack.toml`. The new dev dependency `shellcheck-py` comes from PyPI, already in
the sandbox hosts, and runs inside the existing `test` command. No new environment command,
permission or self-test entry is needed.

## Standards Changes <!-- required -->

- `factory/standards/testing-standard.md`: new section "Deployment files (ADR-026)".
- `factory/standards/coding-standard.md`: new section "Shell scripts (`deploy/`, ADR-026)".
- `AGENTS.md`: the layout lists `deploy/` and the workflows, the summary names the LXC install,
  and one convention records the `Dockerfile` as the source for the uv version and start command.
