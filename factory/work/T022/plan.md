# T022 Plan: Real-Mealie contract run and packaging fixes

Run: RUN-2026-12-01-T022-PLAN. Task: `factory/backlog/tasks/T022-real-mealie-contract-and-packaging-fixes.md` (Epic E4, Milestone M2, depends on T010).

## Goal

Close the M1 loose ends before M2 builds more on the Mealie client. The human work (PR #11) is already in the tree: the CI `mealie` service, the wait step, `MEALIE_TEST_REQUIRED` and the `docker` job in `.github/workflows/ci.yml`, and the contract-run fixes to `MealieClient`, `FakeMealie` and ADR-005. No blocker exists. What is left is the test that keeps compose and CI on one Mealie tag, and the packaging items: pin the uv image, document bind-mount ownership, add `.env.example`, and remove `networkidle` from `tests/browser/`.

## Acceptance Criteria

- [ ] `.github/workflows/ci.yml` runs `factory/validate all` with `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED: "1"` against a `mealie` service. This is already in place; Build confirms it and makes no edit under `.github/`. The "passes on a push" half is shown by the CI run on the PR.
- [ ] `test_ci_pins_the_same_mealie_image_and_requires_contract_tests` passes. It fails if the Mealie image tag in `docker-compose.yml` and in `ci.yml` differ, if either has no explicit `vN.N.N` tag, or if the `validate` step in `ci.yml` lacks `MEALIE_TEST_REQUIRED: "1"`.
- [ ] No `networkidle` appears anywhere under `tests/browser/`. A unit test enforces it. The browser tests still pass, and the plan-form field waits are element waits.
- [ ] The Dockerfile takes uv from `ghcr.io/astral-sh/uv:<x.y.z>`, with no `latest` tag. A unit test enforces it.
- [ ] `README.md` has a section on bind-mount ownership. It says the container runs as uid 10001, so a host directory mounted at `/data` must be writable by it (`chown 10001:10001 <dir>`), and that a named volume needs nothing. It shows a bind-mount `docker run` example.
- [ ] `.env.example` exists at the repo root. It holds `MEALIE_MANAGER_SECRET_KEY` with a placeholder value shorter than 32 characters (so it cannot be used unchanged) and a commented `MEALIE_MANAGER_DATA_DIR`. It has no real secret. `.env` stays git-ignored, and the README tells the reader to copy `.env.example` to `.env`.
- [ ] ADR-005's path table and `FakeMealie` agree with the endpoint paths from the real contract run. Build compares them. Both already match (`.../shopping/lists/{id}/recipe/{recipe_id}`, public `/api/app/about`, `mealplans` ordering), so no change is expected. Fix whichever disagrees if the comparison shows a difference.
- [ ] `factory/validate all` passes.

PRD acceptance tests (AT-...) turned on: none (the task lists none).

## Design

None of the declared design kinds changes: no UI, route, data model or Mealie endpoint is added (new endpoints are T015). No `data-testid` is added.

## Approach

Test and packaging changes only. No change to `src/` is planned.

1. `tests/unit/test_packaging.py` gets these tests, using the existing `_read` helper and regexes (no YAML dependency):
   - `test_ci_pins_the_same_mealie_image_and_requires_contract_tests`: take every `ghcr.io/mealie-recipes/mealie:(\S+)` match in `docker-compose.yml` and `.github/workflows/ci.yml`. Assert each file has exactly one and that the two tags are equal and match `v\d+\.\d+\.\d+`. Assert `ci.yml` contains `MEALIE_TEST_URL:` and `MEALIE_TEST_REQUIRED: "1"` inside the `validate` job, found by slicing the text from `  validate:` to `  docker:`.
   - `test_dockerfile_pins_the_uv_image`: the `COPY --from=ghcr.io/astral-sh/uv:<tag>` line has a tag matching `\d+\.\d+\.\d+`.
   - `test_env_example_has_a_placeholder_key_and_no_real_secret`: the file exists, defines `MEALIE_MANAGER_SECRET_KEY=`, and the value is under 32 characters.
   - `test_readme_documents_bind_mount_ownership`: README contains `10001` and `chown`.
   - `test_browser_tests_do_not_wait_for_networkidle`: no `*.py` under `tests/browser/` contains `networkidle`.
2. `Dockerfile`: replace `uv:latest` with `uv:<x.y.z>`. Use the version `uv --version` reports in the dev environment (it also built `uv.lock`). Keep a one-line comment saying why it is pinned.
3. `README.md`: add a "Bind mounts" subsection under the Docker section, and a line on copying `.env.example` to `.env`. Replace the one-line `.env` generation command with: copy the example, then set the key.
4. `.env.example`: new file.
5. `tests/browser/conftest.py`: add `commit_plan_field(page, selector, value)`. It fills the field and sets `data-stale="1"` on `#plan-form` with `page.evaluate`. It then blurs the field, which fires the `change` event and the htmx `hx-get`. Then `expect(page.locator("#plan-form[data-stale]")).to_have_count(0)` and `expect(page.locator(selector)).to_have_value(value)`. The htmx `outerHTML` swap replaces the form node, so the marker disappearing proves the swap finished. `tests/browser/test_plan_and_save.py` calls it in place of its `fill`/`blur`/`networkidle`/`expect` loop body.
6. Contract and fake check, done by reading: compare ADR-005's table with the routes in `tests/fakes/fake_mealie.py` and the `MealieClient` methods, and edit only on a mismatch. The T015 real-Mealie success shapes (scrape servings, slug, 400, 409) cannot be exercised, because v2.8.0 refuses every address a fixture server could use. That limit is already in ADR-005, and it is not new work here.

Files affected: `tests/unit/test_packaging.py`, `tests/browser/conftest.py`, `tests/browser/test_plan_and_save.py`, `Dockerfile`, `README.md`, `.env.example` (new). Possibly `factory/adr/ADR-005-mealie-integration.md` and `tests/fakes/fake_mealie.py` only if the comparison finds a mismatch.

## Slices

1. Write the five new tests in `tests/unit/test_packaging.py`. Run them and confirm the pin-and-uv, `.env.example`, README and `networkidle` tests fail. The CI-pin test should already pass because PR #11 is in.
2. `Dockerfile`: pin uv.
3. `.env.example` and the README edits.
4. Browser helper `commit_plan_field`, use it in `test_plan_and_save.py`, and remove `networkidle`. Run `uv run pytest tests/browser` several times to check for flakiness.
5. ADR-005 against `FakeMealie` and `MealieClient` comparison. Fix on mismatch only.
6. `factory/validate all`. `docker build` is not run locally. The CI `docker` job covers it. The Dockerfile edit is a tag only, so the risk is small.

## Test Plan

| Criterion | Proof |
|---|---|
| CI contract run with `MEALIE_TEST_REQUIRED=1` | `test_ci_pins_the_same_mealie_image_and_requires_contract_tests` (static); the PR's CI run (real) |
| Same Mealie tag in compose and CI | the same test |
| No `networkidle`, browser tests pass | `test_browser_tests_do_not_wait_for_networkidle`; `uv run pytest tests/browser` repeated; `factory/validate test` |
| uv image pinned | `test_dockerfile_pins_the_uv_image`; CI `docker` job builds it |
| Bind-mount README | `test_readme_documents_bind_mount_ownership` |
| `.env.example` | `test_env_example_has_a_placeholder_key_and_no_real_secret` |
| ADR-005 and fake agree | review by reading; the existing contract tests, which pass in CI against v2.8.0 |
| Everything | `factory/validate all` |

## Risks

- **Marker approach in the browser helper:** if the swap does not replace `#plan-form` (for example a changed `hx-swap`), the marker never goes away and the test times out. The failure is loud, not a silent pass. The current template uses `hx-target="#plan-form" hx-swap="outerHTML"`.
- **Blur does not fire `change`:** `page.fill` followed by `blur()` already worked in the existing test. The helper keeps that order.
- **uv tag does not exist on ghcr:** CI's `docker` job would fail. Build uses the version the dev machine runs, which is a published release. A mismatch shows up on the PR.
- **Regex over YAML is brittle:** the test slices on `  validate:` and `  docker:`. A job rename fails the test, which is what the test is for. The failure message names the cause.
- **Contract tests cannot run locally without Mealie:** they skip locally and run in CI with `MEALIE_TEST_REQUIRED=1`. Acceptance for the first criterion depends on the PR's CI.

## Decisions

Also appended to `factory/decisions.md`.

- No blocker: the human CI edit and contract-run fixes are in the tree, so Build starts immediately and makes no `.github/` edit.
- `test_ci_pins_...` sits in `tests/unit/test_packaging.py` and uses regexes, so no PyYAML dependency is added.
- The uv image is pinned to the exact version in use at Build time, and a test rejects `latest`.
- The `networkidle` replacement is a stale-marker element wait on `#plan-form`, and a unit test stops it coming back.
- The T015 real-Mealie success shapes are left as a documented limit, because v2.8.0 refuses all fixture addresses.
- The README says to `chown 10001:10001` bind-mounted directories. `.env.example` uses a short placeholder key that the app's own 32-character rule rejects.
