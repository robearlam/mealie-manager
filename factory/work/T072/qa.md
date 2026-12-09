# QA Review — T072: Show the version from git tags in the app

Task: T072
Run: RUN-2026-12-09-T072-QA
Base commit: 3e23fcaa46b768671b4ff4507c50d3141cd96068
Date: 2026-12-09

## Verdict

**Pass With Minor Issues**

Every acceptance criterion is met, and I reproduced `factory/validate all` myself: PASS 3/3 (lint,
typecheck, test: 2000 passed, 70 skipped, 12 deselected). There are no blocking issues. One
non-blocking spec question came out of the correctness pass: `docker-compose.yml` builds pass no
version. It is in the decision log. I could not run a Docker build here (see Test Coverage Review).

## Acceptance Criteria Review

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | AT-064 enabled (marker removed, nothing else changed) and passes | Met | Diff of `tests/acceptance/test_f63_version_in_app.py` removes only the seven `@pytest.mark.skip` lines plus the now-unused `import pytest`. Ruff needs that import gone, and no assertion changed. `acceptance.toml` AT-064 `enabled = true`. All seven pass. |
| 2 | `pyproject.toml` dynamic version, `hatch-vcs`, `source = "vcs"`, fallback `0.0.0`, ADR-027 describe command; `uv sync --locked` passes | Met | `pyproject.toml:3,34,37-42`. `uv.lock` drops the root `version`. `test_f63_pyproject_takes_its_version_from_git_tags` passes. `factory/validate` runs `uv run --locked` and built the project cleanly. |
| 3 | `create_app` reads the version once through `get_version()`; footer and `/healthz` use it; `Overrides(app_version=...)` replaces it | Met | `main.py:67-68,92`. `version.py` matches ADR-027. `Overrides.app_version` is the last field and has a default. Covered by `test_f63_version_is_read_once_at_startup`, `test_f63_login_footer_and_healthz_show_the_stubbed_version` and `tests/unit/test_version.py`. |
| 4 | `/login`, `/setup` (and signed-in pages) show `Mealie Manager 9.9.9` stubbed and the installed version unstubbed | Met | `base.html:35` puts the footer after `</main>`, outside every block. Covered by `test_f63_every_page_has_the_footer_including_setup_and_signed_in_pages` and `test_f63_unstubbed_footer_equals_the_installed_version`. |
| 5 | `base.html` renders bare; `test_web_shell.py` passes unchanged | Met | The file is not in the diff, and it passes. The Jinja global is undefined on a bare render, and Jinja renders that as empty text, not an error. |
| 6 | Footer CSS uses tokens only | Met | `app.css:144-151` plus the `<640px` padding rule. Colour is `var(--ink-muted)` and spacing uses tokens. `max-width: 1120px` copies `body > main`, and 13px is the plan's recorded decision because there are no font-size tokens. `test_app_css_uses_tokens_and_one_focus_rule` passes. |
| 7 | `/healthz` returns `{"status":"ok","version":...}`; health and auth tests pass | Met | `health.py:9-11`. `test_healthz_returns_ok` now compares against `importlib.metadata.version`, a stricter assertion. `test_old_health_route_is_gone` and `test_auth_routes.py` pass. |
| 8 | Dockerfile: one `ARG APP_VERSION=0.0.0` before the first `uv sync`, pretend version on both sync lines, no `ENV`, OCI label; HEALTHCHECK, CMD and uv pin tests pass; `.dockerignore` keeps `.git` | Met | `Dockerfile:16-25`. The `ARG` comes after the apt layer, as the plan decided. Covered by `test_f63_dockerfile_passes_the_version_to_both_uv_syncs`, the new `test_dockerfile_sets_no_persistent_pretend_version` and the existing packaging tests. |
| 9 | `factory/validate all` passes in a tagless or shallow checkout; no test depends on a specific version value | Met | No tags exist in this checkout, and the run passed. Every assertion compares with `importlib.metadata.version(...)` or the stub `9.9.9`. |

No mockup is named, so no screen comparison applies. The task changes nothing under `.github/`, and
the diff confirms it. Packs: `factory/packs/` is not in use for this task.

## Correctness Pass Findings

1. **Dockerfile:16: local builds report `0.0.0` (nit).** Partly rejected, partly a spec question.
   - **`deploy.sh --build`: rejected for this task.** T072 puts the deploy scripts out of scope.
     ADR-027 ("Scripts") and AT-067 ("deploy.sh --build passes --build-arg APP_VERSION", M15) plan
     that change for later. Until then, `0.0.0` is the consequence ADR-027 accepts for a build with
     no `APP_VERSION`.
   - **`docker-compose.yml` `build: .`: spec question, non-blocking.** ADR-027 names only
     `deploy.sh`, `create-lxc.sh` and `release.yml` as places that pass the version, so
     compose-built images will keep showing `0.0.0` after M15 too. That is a gap in the spec, not a
     defect in T072. The resolution is in the decision log (T072, QA stage).
2. **pyproject.toml:45: `cache-keys` git entry without `.git` in the Docker context (nit).**
   Rejected, as not reproducible.
   - uv reads `cache-keys` only to decide whether to reuse a cached build. A fresh image layer has
     no cached build to reuse.
   - When uv cannot read the git commit or tags, it logs at debug level and skips that key; it does
     not fail the sync.
   - Both `uv sync` lines set `SETUPTOOLS_SCM_PRETEND_VERSION`, because the `ARG` defaults to
     `0.0.0`. So `hatch-vcs` never needs `.git`.
   - I could not run the build here (see Test Coverage Review). The CI `docker` job builds this
     exact context without `.git` (`docker build -t mealie-manager:ci .`) and checks `/healthz`, so
     it tests this before merge.

## Issues

| # | Severity | Blocking | Issue | Why it doesn't block |
|---|---|---|---|---|
| 1 | Low | No | Spec question: `docker-compose.yml` `build: .` passes no `APP_VERSION`, so compose-built images show `Mealie Manager 0.0.0`. | ADR-027 accepts `0.0.0` for builds without `APP_VERSION` and doesn't list compose as a place that passes the version. No acceptance criterion covers it. Resolved in the decision log. |

### Follow-ups

Candidate follow-up task, for M15 planning: decide whether `docker-compose.yml` should pass
`args: APP_VERSION` (worked out by `deploy/release/version.py`), or whether the README should say
that compose builds report `0.0.0`. M15 should also confirm in CI that the image's footer and
`/healthz` show the passed version, not only a 200.

## Test Coverage Review

- Each criterion has a test that would fail without the change.
  - Footer: the stubbed and unstubbed tests check the `footer` tag on `/login`, `/setup` and `/`.
  - `/healthz` body: the updated integration test and AT-064.
  - Read once: the stubbed test proves the override wins.
  - Fallback: the unit test monkeypatches `version`.
  - pyproject and Dockerfile shape: the AT-064 static tests and the new no-`ENV` test.
- The tests are deterministic: there is no network, and the stub goes through `Overrides` (D-044).
  No acceptance test defines its own stand-in of an internal interface.
- Contract check: the only earlier test file whose assertions changed is
  `tests/integration/test_health.py`. ADR-027 tells this task to update it, and the change makes
  the assertion stricter, not weaker. No assertion of an active acceptance test was weakened.
- **Not run (not counted as passed):** I did not run `docker build` or start a container, because
  QA may run only `factory/validate` and read-only git. These criteria depend on it:
  - criterion 8 at runtime: the label value, and the pretend version reaching the installed
    metadata;
  - correctness-pass finding 2: `uv sync` with no `.git`.

  Static tests cover criterion 8's Dockerfile shape. The CI `docker` job is the runtime check.
