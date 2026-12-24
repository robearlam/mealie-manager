# ADR-027: Versions from git tags, one version helper and a manual Release workflow

Date: 2026-12-09

## Status

Accepted (RUN-2026-12-09-PROJECT-ARCHREV). Amends ADR-001 (the version in `pyproject.toml`, the
image build) and ADR-026 (the "Image workflow" part is replaced; the scripts gain a version). The
rest of ADR-026 stands.
Superseded by ADR-028 for the `create-lxc.sh` bullet under "Scripts" only.

## Context

PRD 012 makes releases `vX.Y.Z` git tags, derives the version from them (nothing commits a bump to
`main`), shows it in the app, and replaces publish-on-every-merge with a manual Release workflow.
The PRD fixes the behaviour. It leaves open the `hatch-vcs` options, how the app gets the version
into `base.html` (which tests render with no request), what the scripts do when there is no git
history, and how the workflow's checks are written.

`pyproject.toml` already uses `hatchling`, so `hatch-vcs` is a plain addition to its build
requirements.

## Decision

**Version source.** `pyproject.toml`: `dynamic = ["version"]`, no static `version`;
`[build-system] requires = ["hatchling", "hatch-vcs"]`; `[tool.hatch.version] source = "vcs"`;
`[tool.hatch.version.raw-options]` with `fallback_version = "0.0.0"` and
`git_describe_command = ["git", "describe", "--dirty", "--tags", "--long", "--match",
"v[0-9]*.[0-9]*.[0-9]*"]`, so only release tags count (`v1.2`, `v1.2.3-rc1` and `latest` are ignored,
as in the helper). The default `guess-next-dev` scheme gives `X.Y.(Z+1).devN+g<sha>`, the format the
helper prints. A dirty tree adds a date suffix to the local part; only the helper's clean-tree output
is promised to match. `uv.lock` is regenerated with `uv lock`. No `factory/validate` result depends on
a specific value: in a shallow checkout the version is the fallback or a dev string.

**One version function.** `src/mealie_manager/version.py` has `get_version() -> str`:
`importlib.metadata.version("mealie-manager")`, or `"0.0.0"` on `PackageNotFoundError`. `create_app`
calls it once and stores the string as `app.state.app_version`. `Overrides` gains an optional
`app_version: str | None = None` (a defaulted field, so existing `Overrides(...)` calls are
unchanged); when set it replaces the call. This is how tests stub `9.9.9`.

**Footer.** `create_app` also sets `app.state.templates.globals["app_version"]` to that string, so
`base.html` renders it with no request or context (`test_web_shell.py` renders it bare).
`base.html` gets `<footer data-testid="app-version">Mealie Manager {{ app_version }}</footer>`
after `</main>`. CSS goes in `web/static/app.css` using tokens only (small, muted, centred), with no
new colour. `data-testid="app-version"` is added to the design standard's list.

**`/healthz`.** `health.py` returns `{"status": "ok", "version": request.app.state.app_version}`
(`dict[str, str]`). It stays public and is still read as only a 200 by the `HEALTHCHECK`, `ci.yml`
and `deploy.sh`.

**Dockerfile.** `ARG APP_VERSION=0.0.0` goes before the first `uv sync`. Both `uv sync` steps run with
`SETUPTOOLS_SCM_PRETEND_VERSION=$APP_VERSION` (the one variable `hatch-vcs` reads, set on the
`RUN` line, not as a persistent `ENV`). `LABEL org.opencontainers.image.version=$APP_VERSION` is added
after the `ARG`. `.dockerignore` keeps `.git` out. A packaging test checks `pyproject.toml` and the
`Dockerfile` as the PRD says.

**`deploy/release/version.py`.** A single stdlib-only file (Python 3.11+), the only place a version
is worked out. `describe` and `next --bump` are a small `argparse` CLI, with the exit codes and
messages of the PRD (bad command or `--bump`: 2 with usage; not a repo: 1 `Not a git repository.`;
already released: 1). It runs `git` in the current directory, lists tags with `git tag --list`, keeps
only `^v(\d+)\.(\d+)\.(\d+)$`, and sorts by the integer tuple. `describe` uses `git describe --tags
--long --match 'v[0-9]*.[0-9]*.[0-9]*'` and the short sha is 7 characters (`--abbrev=7`). It is
tested through `subprocess` against throwaway repos with fixed `GIT_AUTHOR_DATE` and
`GIT_COMMITTER_DATE`. The parity test against `hatch-vcs` skips, with a reason, only if the
build cannot fetch `hatch-vcs` (offline).

**Scripts.** Each runs the helper in a subshell from its own repo root,
`(cd "$ROOT" && python3 deploy/release/version.py describe)`. As with the commit lookup in ADR-026,
this is a read-only local lookup: it is plain (not through `run`), also runs in a dry run, and never
makes the script fail. When it fails (no `git`, an archive with no `.git`, no `python3`), the version
is `0.0.0`.

- `deploy.sh --build` prints and runs `docker build --build-arg APP_VERSION=<version> -t
  mealie-manager:local <root>`. Without `--build`, nothing changes.
- `create-lxc.sh` always prints `Deploying Mealie Manager <version> (commit <short sha>).` before it
  pushes anything, then the existing dirty-tree notice (exact wording unchanged, and not printed for
  a clean tree). The `uv sync` line keeps `UV_PYTHON_INSTALL_DIR=…` and `uv sync --locked --no-dev`
  on one line, and gains `SETUPTOOLS_SCM_PRETEND_VERSION=<version>` beside them (both create and
  `--update`), so the existing substring and order checks still hold.

**Release workflow.** `.github/workflows/release.yml` replaces `image.yml`, which is deleted. Only
`workflow_dispatch`, with inputs `bump` (choice `minor`/`patch`/`major`, default `minor`) and
`dry_run` (boolean, default `false`). `permissions: contents: write, packages: write, checks: read`;
`concurrency: {group: release, cancel-in-progress: false}`. One job, steps in the PRD's order:

1. Refuse unless `github.ref` is `refs/heads/main`: `Releases are made from main only.`
2. `actions/checkout@v4` with `fetch-depth: 0`.
3. `gh api` on `repos/${{ github.repository }}/commits/<sha>/check-runs` (paginated), requiring a
   `success` conclusion for the runs named `validate` and `docker` (the `ci.yml` job names), with
   `GH_TOKEN: ${{ github.token }}`. Otherwise `CI has not passed on <sha>; release refused.`
4. `python3 deploy/release/version.py next --bump "${{ inputs.bump }}"`, output to a step output and
   to `$GITHUB_STEP_SUMMARY` with the PRs since the previous tag. A non-zero exit fails the job.
5. `docker/setup-qemu-action@v3`, `docker/setup-buildx-action@v3`, `docker/login-action@v3`
   (skipped on a dry run), `docker/metadata-action@v5` with `flavor: latest=false` and explicit
   `type=raw` tags `X.Y.Z`, `X.Y`, `latest`, and `docker/build-push-action@v6` for
   `linux/amd64,linux/arm64` with `build-args: APP_VERSION=X.Y.Z` and `push: ${{ !inputs.dry_run }}`.
   Labels are the metadata action's, with `org.opencontainers.image.version` forced to `X.Y.Z` via
   the action's `labels:` input.
6. Unless `dry_run`: `git tag -a vX.Y.Z -m "vX.Y.Z"`, `git push origin vX.Y.Z`, then
   `gh release create vX.Y.Z --verify-tag --generate-notes --title "vX.Y.Z"`. The image push step
   comes before these. A dry run ends with `Dry run: would release vX.Y.Z.` in the summary.

Every action is pinned to a major version. `${{ inputs.* }}` values reach shell steps through `env:`,
not by interpolation into the script. `ci.yml` is unchanged; it has no tag trigger.

**README.** A `## Releases` section after `## Deploying`. The "Published image" subsection says
only releases publish and keeps `latest`, `sha-`, `docker login ghcr.io` and `read:packages`
(older `sha-…` images remain), so AT-063 still passes.

**Testing.**

- `release.yml` is parsed with PyYAML as ADR-026 does (`on` loads as `True`). Tests also check that
  `image.yml` is absent and that no file in `.github/workflows/` has a `push` trigger with `tags`.
- The new acceptance tests are `tests/acceptance/test_f63_*.py` onward, as new AT entries.
  Superseded AT-060 tests (`test_f59_image_workflow.py`) are removed with `image.yml`.
- `test_healthz_returns_ok` and `tests/integration/test_docker_deploy.py:230` are ordinary tests
  and are updated in the same task as the code they cover.
- Nothing runs the workflow, `docker buildx` or a push.

## Consequences

- Nothing commits a version; the first `v0.1.0` is a human run of Release.
- A build with no git history and no `APP_VERSION` is `0.0.0`, silently. The Dockerfile, both
  scripts and the workflow all pass the version, and tests check each.
- The Proxmox host needs `python3` and `git` to know its version; without them it deploys as `0.0.0`.
- Building the project now downloads `hatch-vcs` from PyPI (already in the sandbox domains).
- Dev installs keep their version from the last `uv sync` until re-synced.
- The check-run and tag-order logic is only proved by a real run; a dry run is the mitigation.
- Until the first release, `latest` is the stale image from increment 11.

## Alternatives Considered

- **Committing a bump to `main` (static `version`):** `main` is protected, and the bump would be
  one more thing to forget.
- **`setuptools-scm` directly or a hand-written `_version.py`:** `hatchling` is already the backend,
  and `hatch-vcs` is its supported way.
- **A Jinja context processor for the footer:** it needs a request, and `base.html` is rendered bare
  in tests; a global does not.
- **Reading the version on each request:** the PRD says once; metadata does not change at runtime.
- **A published `ci.yml` workflow call (`workflow_run`) to gate the release:** the PRD asks for a
  manual run that reads the commit's check runs.
- **Failing the scripts when the version can't be read:** would break deploys from an archive
  without `.git`, which ADR-026 supports.
