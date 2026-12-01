# T026 Build: Design tokens, fonts and page frame

Run: RUN-2026-12-01-T026-BUILD-REV2. Status: committed.

## Summary

Slices 1 to 4 are done: tokens, five self-hosted fonts, the page frame (`app.css`, `base.html`, `render()` passing `request`), the centred auth card, and the tests. The Pico file was deleted by a human in commit 194416b and was not recreated. `test_f13_pico_css_is_gone` now passes.

Slice 5 (the manual visual pass at 1280px and 390px, light and dark) was NOT done. This session cannot drive a browser and look at screenshots. The Playwright browser tests (setup, login, plan, suggestions) pass against the new frame, but nobody has compared the pages with `factory/design/screens/*.png`. Treat the visual check as an open follow-up for QA or a human.

## Packaging check

- `Dockerfile` runs `COPY src ./src`, so `src/mealie_manager/web/static/fonts/` ships in the image.
- `pyproject.toml` has `[tool.hatch.build.targets.wheel] packages = ["src/mealie_manager"]`, which includes non-Python files under the package.
- `.dockerignore` and `.gitignore` contain no rule that excludes `woff2`, `fonts` or `static`.
- No wheel was built. This was checked by reading the config, not by listing wheel contents.

## Font pinning

`factory/vendor.lock.json` records url, sha256, byte size and `mirror_checked: true` for all five woff2 files. Build could not recompute the digests this session: `shasum` was denied. The lock entries were written by `factory-fetch` during the earlier pass, which fetched each file with `--sha256` after learning the digest. The acceptance test confirms every font URL serves a body starting `wOF2`.

## Files Changed

- New: `src/mealie_manager/web/static/tokens.css` (verbatim copy), `fonts.css`, `fonts/*.woff2` (five files), `factory/vendor.lock.json`.
- Rewritten: `src/mealie_manager/web/static/app.css`, `templates/base.html`, `templates/pages/login.html`, `templates/pages/setup.html`.
- Edited: `src/mealie_manager/web/rendering.py` (passes `request`), `tests/acceptance/test_f13_designed_look.py` (skip markers and unused import removed), `tests/integration/test_web_shell.py` (Pico test replaced with five new tests), `factory/backlog/acceptance.toml` (AT-014 enabled), `factory/decisions.md`.
- Deleted by a human (commit 194416b): `src/mealie_manager/web/static/pico.classless.min.css`.

## Validation Evidence

- `factory/validate all`: PASS (3/3).
  - lint: PASS, 165 files formatted.
  - typecheck: PASS, no issues in 160 source files.
  - test: PASS, 1052 passed, 34 skipped, 3 deselected.

## Acceptance Tests Enabled

AT-014 (`tests/acceptance/test_f13_designed_look.py`, nine tests): skip markers removed and `enabled = true` set in `factory/backlog/acceptance.toml`. All nine pass.

## Assumptions and Follow-ups

- Removed the now-unused `import pytest` from the F13 acceptance file (ruff requirement); no assertions changed.
- Open: slice 5 visual pass, as above.

## Standards Additions

Classes `.brand`, `.auth-card`, `.field`, `.btn`, `.btn-secondary`, `.btn-quiet`; the `nav` element has `aria-label="Main"`.
