# Change PRD — Mealie Manager: versioned releases

## Goal

Mealie Manager has no real version: `pyproject.toml` says `0.1.0` forever, the repo has no git tags, and increment 11 publishes an image on every merge to `main`. This change brings proper versioning, built on four parts:

- **Releases are git tags:** semantic versions `vX.Y.Z`, starting at `v0.1.0`.
- **The version comes from those tags**, so nothing has to commit a "bump" to the protected `main`.
- **The app shows which version is running.**
- **A human publishes a release by hand** from GitHub Actions: they choose `minor` for new features, `patch` for fixes, or `major`. Only a release publishes a Docker image, and `latest` always means the newest release.

## Changes to Existing Features

1. **`/healthz` reports the version.**
   - **Today:** it returns `{"status": "ok"}`, which `tests/integration/test_health.py::test_healthz_returns_ok` asserts exactly.
   - **Instead:** it returns `{"status": "ok", "version": "<running version>"}`. The status code and the `status` value are unchanged. The Dockerfile's `HEALTHCHECK`, `ci.yml`'s `docker` job and the deploy scripts only check for a 200, so they keep working.
   - **Example:** in an image released as `v0.2.0`, `GET /healthz` returns `{"status": "ok", "version": "0.2.0"}`.
2. **Publishing moves from every merge to a manual release (AT-060).**
   - **Today:** `.github/workflows/image.yml` (increment 11, Feature 1) pushes `latest` and `sha-…` on every push to `main`, and version tags on a pushed `v*` tag.
   - **Instead:** `image.yml` is deleted, and the new Release workflow (Feature 3) is the only thing that publishes images. AT-060 is replaced by Feature 3's acceptance test.
   - **Example:** merging a PR to `main` publishes nothing. Running Release with `bump: minor` when the newest tag is `v0.1.0` publishes `0.2.0`, `0.2` and `latest`.
3. **`deploy/docker/deploy.sh --build` labels its build with the version (AT-061).**
   - **Today:** it runs `docker build -t mealie-manager:local <repo root>`.
   - **Instead:** it runs `docker build --build-arg APP_VERSION=<version> -t mealie-manager:local <repo root>`, where `<version>` comes from Feature 2's helper. Without `--build`, nothing changes. The default image stays `ghcr.io/robearlam/mealie-manager:latest`, which now means the newest release.
   - **Example:** on a checkout of the commit tagged `v0.2.0`, `--dry-run --build` prints `+ docker build --build-arg APP_VERSION=0.2.0 -t mealie-manager:local <repo root>`.
4. **`deploy/proxmox/create-lxc.sh` installs with the version, and says which version it deploys (AT-062).**
   - **Today:** create and `--update` run `uv sync --locked --no-dev` in the container, and the script prints `Deploying commit <short sha>; …` for a dirty tree.
   - **Instead:**
     - `uv sync` runs with `SETUPTOOLS_SCM_PRETEND_VERSION=<version>` from Feature 2's helper (the pushed archive has no `.git`).
     - Before pushing, the script always prints `Deploying Mealie Manager <version> (commit <short sha>).`
     - The dirty-tree warning stays, after that line.
   - **Example:** `--dry-run --update 123` on a checkout at the `v0.2.0` tag prints `Deploying Mealie Manager 0.2.0 (commit 1a2b3c4).`, and its `uv sync` line includes `SETUPTOOLS_SCM_PRETEND_VERSION=0.2.0`.

Nothing else changes: every other acceptance test keeps running as it is.

## New Features

### 1. The version comes from git tags, and the app shows it

**Where the version comes from:**
- `pyproject.toml` drops `version = "0.1.0"` for `dynamic = ["version"]`.
- `hatch-vcs` is added to `[build-system] requires`.
- `[tool.hatch.version]` gets `source = "vcs"` with a fallback version of `0.0.0`. A build with no git history and no version given then gets `0.0.0`, not an error.
- Release tags match `v[0-9]*.[0-9]*.[0-9]*`.

**Where the app reads it:**
- At startup the app reads its version once, with `importlib.metadata.version("mealie-manager")`. One function returns it, and the footer and `/healthz` both use that function.

**What the user sees:**
- Every page that extends `base.html`, the login and setup pages included, gets a footer, `<footer data-testid="app-version">Mealie Manager <version></footer>`.
- It's styled from the design tokens: small, muted text, centred below `main`, with no new colours.

**Docker:**
- The `Dockerfile` gains `ARG APP_VERSION=0.0.0`.
- It passes the value to both `uv sync` steps as `SETUPTOOLS_SCM_PRETEND_VERSION`.
- It sets the OCI label `org.opencontainers.image.version` to it.
- The `.dockerignore` keeps leaving out `.git`.

How you'd know it works:
- With the app's version function stubbed to return `9.9.9`, `GET /login` shows `Mealie Manager 9.9.9` in `[data-testid="app-version"]`, and `GET /healthz` returns `{"status": "ok", "version": "9.9.9"}`.
- Unstubbed, the footer equals `importlib.metadata.version("mealie-manager")`.
- A packaging test checks:
  - `pyproject.toml` has `dynamic = ["version"]`, no static `version`, `hatch-vcs` in the build requirements and `source = "vcs"`
  - the `Dockerfile` declares `ARG APP_VERSION` before the first `uv sync`, and uses it in `SETUPTOOLS_SCM_PRETEND_VERSION` for both `uv sync` steps
- `uv sync --locked` and `factory/validate all` still pass. They pass in CI's shallow checkout too, where the fallback or a dev version is used.

### 2. `deploy/release/version.py`: the one place versions are worked out

A standard-library Python script (no third-party imports, Python 3.11+, so the Proxmox host's `python3` runs it). It runs git in the current directory and has two commands:

- **`python3 deploy/release/version.py describe`** prints the version of `HEAD`:
  - If `HEAD` carries a release tag `vX.Y.Z`, it prints `X.Y.Z`.
  - If the newest release tag reachable from `HEAD` is `vX.Y.Z`, N commits back, it prints `X.Y.(Z+1).devN+g<7-char sha>`. That's the format `hatch-vcs` gives the same commit, so a dev install and a deployed copy agree.
  - With no release tag at all, it prints `0.0.0+g<7-char sha>`.
- **`python3 deploy/release/version.py next --bump minor|patch|major`** prints the version the next release gets, from the highest release tag in the repo, sorted by version, not by date:
  - With no release tag, it prints `0.1.0` whatever the bump.
  - From `0.3.4`: `patch` → `0.3.5`, `minor` → `0.4.0`, `major` → `1.0.0`.
  - If `HEAD` already carries a release tag, it exits 1 with `HEAD is already released as vX.Y.Z.` on stderr.

Tags that aren't exactly `v` + three dot-separated numbers (for example `v1.2`, `v1.2.3-rc1` or `latest`) are ignored. A bad `--bump` or command exits 2 with usage on stderr. Outside a git repo, it exits 1 with `Not a git repository.`

How you'd know it works:
- Tests build throwaway git repos in a temp folder, with fixed author dates, and check every case above.
- In a repo tagged `v0.1.0` with 3 commits since, `describe` prints `0.1.1.dev3+g<sha>`, and `next --bump minor` prints `0.2.0`.
- `next` with tags `v0.9.0` and `v0.10.0` gives `0.11.0` for `minor`, which proves the sort is by version.
- `uv run --locked python -c` with `hatch-vcs` in that same repo gives the same `describe` string. This test is skipped with a reason when `hatch-vcs` can't build offline.

### 3. A manual Release workflow publishes a version

A new `.github/workflows/release.yml` runs only on `workflow_dispatch`, with inputs:

- `bump`: a choice of `minor`, `patch`, `major`, default `minor`
- `dry_run`: a boolean, default `false`

It has `permissions: contents: write, packages: write, checks: read` and `concurrency: release` (it never cancels a run in progress). One job does, in order:

1. **Refuses** unless it's run on `main`: `Releases are made from main only.`
2. **Checks out** with full history (`fetch-depth: 0`).
3. **Requires green CI on the commit.** Through `gh api`, it reads the check runs for the commit and requires `validate` and `docker` to have concluded `success`. Otherwise it fails with `CI has not passed on <sha>; release refused.`
4. **Works out the version:** `python3 deploy/release/version.py next --bump <bump>` gives `X.Y.Z`, written to the job summary along with the list of PRs since the previous tag. If the commit is already released, it fails with the helper's message.
5. **Builds the image** for `linux/amd64,linux/arm64` (Buildx and QEMU) with `--build-arg APP_VERSION=X.Y.Z`:
   - **Tags:** `ghcr.io/robearlam/mealie-manager:X.Y.Z`, `:X.Y` and `:latest`, through `docker/metadata-action` with explicit `type=raw` tags.
   - **Labels:** `org.opencontainers.image.source`, `.revision` and `.version` = `X.Y.Z`.
   - **Pushing:** it pushes unless `dry_run`. It logs in with `GITHUB_TOKEN`.
6. **Tags and releases, unless `dry_run`:**
   - creates the annotated tag `vX.Y.Z` on the commit and pushes it
   - then runs `gh release create vX.Y.Z --verify-tag --generate-notes --title "vX.Y.Z"`, which makes notes from the PRs merged since the previous tag

   The image is pushed before the tag. So a failed build leaves no tag, and a re-run after a failed tag push simply produces the same version again.

A dry run does steps 1 to 5 without pushing anything, and ends with `Dry run: would release vX.Y.Z.` in the summary. Every third-party action is pinned to a major version, like `ci.yml`.

How you'd know it works:
- A test parses `release.yml` and checks:
  - the only trigger is `workflow_dispatch`, with the two inputs, their choices and their defaults
  - the permissions and the concurrency group above
  - the check-run step names `validate` and `docker`
  - `version.py next` is called with the `bump` input
  - the build has both platforms and `APP_VERSION`, and pushes only when not `dry_run`
  - the three tags
  - the image push comes before the tag push and `gh release create`
  - nothing in the repo triggers on `push` with tags any more
- A test checks that `.github/workflows/image.yml` no longer exists.
- After merge, a human's first run (`bump: minor`, on a repo with no tags) creates `v0.1.0` and publishes `0.1.0`, `0.1` and `latest`.

### 4. README: Versions and releases

`README.md` gains a `## Releases` section after `## Deploying`, and every other section stays as it is. It covers:

- **Version numbers:** versions are `vX.Y.Z` git tags; `minor` is for new features, `patch` for fixes, and `major` for breaking changes.
- **Making a release:** Actions → Release → Run workflow → choose the bump. A dry run first is optional. The release is refused while CI on `main` is red.
- **The tags you get:** `X.Y.Z`, `X.Y` and `latest`. Pin a version with `deploy/docker/deploy.sh --image ghcr.io/robearlam/mealie-manager:0.2.0`.
- **Seeing what's running:** the page footer and `/healthz` show the version.

`## Deploying`'s "Published image" text changes to say images are published only by releases.

How you'd know it works:
- A test checks the `## Releases` heading comes after `## Deploying`, and mentions `Release`, `minor`, `patch` and `/healthz`.
- AT-063's README checks still pass.

## Compatibility

- **No data or migration changes.**
- **`/healthz` gains a field.** That's additive: nothing in the repo reads its body except `test_health.py`.
- **Image names.** Existing `latest` and `sha-…` images that increment 11 published stay in the registry. From now on, only releases add tags, so after the first release `latest` points at `0.1.0`.
- **Dev installs.** These show a version like `0.1.1.dev3+g1a2b3c` until the next `uv sync` after a new tag. That's expected, and harmless.

## Stack Changes

- **`hatch-vcs`** joins the build requirements (`[build-system] requires`). It isn't a runtime or dev dependency, and it's downloaded from PyPI, already in the sandbox hosts.
- **`uv.lock`** is regenerated for the dynamic version.
- **GitHub Actions in `release.yml`:** the same `docker/*` actions as `image.yml` used, plus `actions/checkout@v4`. `gh` is preinstalled on GitHub's runners.

No change to `factory/stack.toml`.

## Delivery Milestones

1. **Version source:** Features 1 and 2, and Change 1. The app knows and shows its version, and the helper is in place.
2. **Release:** Feature 3 and Changes 2 to 4, then Feature 4.

## Out of Scope

- **Deciding the bump automatically** from commit messages or PR labels (release-please, semantic-release). The factory's PR titles don't follow such a format, so the human chooses.
- **A `CHANGELOG.md`.** The GitHub Release notes are the changelog.
- **Pre-release or release-candidate versions, signing or attesting images, and Docker Hub.**
- **Deleting the `latest` and `sha-…` images increment 11 published.**
- **Creating the first release.** It's a manual run after this ships, as described in Feature 3.

## Environment

None new. Release uses `GITHUB_TOKEN`. For the first release the human makes sure the `Release` workflow may run on `main`: Actions must be enabled, which they are for CI.
