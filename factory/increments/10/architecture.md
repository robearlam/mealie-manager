# Architecture Review — Increment 10

Date: 2026-12-08

## Summary <!-- required -->

The existing architecture holds. The change is one pytest option in `pyproject.toml`:
`addopts` gains `--ignore-glob=.env*`. No application code, interface, data, dependency or CI
step changes. The only decision to touch is ADR-003, which spells out the `addopts` string, so
ADR-025 records the new value.

## ADR Changes <!-- required -->

- New: `factory/adr/ADR-025-pytest-skips-env-files.md`, which amends ADR-003 (pytest config).
- ADR-003: its Status line now names ADR-025. Nothing is superseded.

## Contract Impact <!-- required -->

None

ADR-025 changes pytest configuration, not a function, method, class, route or message. A search
of `tests/` for `addopts`, `ignore-glob`, `pytest.ini_options` and `pyproject.toml` found no
match.

## Stack Changes <!-- required -->

None

## Standards Changes <!-- required -->

None
