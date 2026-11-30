# T022 — Real-Mealie contract run and packaging fixes
Epic: E4
Milestone: M2
Depends on: T010
Size: M
Priority: 110
Acceptance tests: None

## Summary

M1's save path and Mealie client have never run against a real Mealie, and the packaging has a few
loose ends (T010 follow-ups). Close them before M2 builds more on the same client.

## Done by a human before M2 (PR #11)

- The `.github/workflows/ci.yml` edit is in: a `mealie` v2.8.0 service, a wait step,
  `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED: "1"` on the validate step, and a `docker` job.
- The contract suite was run against real Mealie v2.8.0, and the 4 failures were fixed in
  `MealieClient`, `FakeMealie` and the tests: float `recipeServings`, meal-plan date order, public
  `/api/app/about`, and the recipe update helper. The T009 per-recipe add-to-list path is
  confirmed, and ADR-005 is corrected.
- What's left for this task is the `test_ci_pins_...` test and the packaging items below. Build
  can start straight away, with no blocker.

## Scope

In scope:
- A human or the factory edits `.github/workflows/ci.yml` first (agents are guarded from
  `.github/`): a `mealie` service at the same tag as `docker-compose.yml`, a wait step,
  `MEALIE_TEST_URL` and `MEALIE_TEST_REQUIRED: "1"` on the validate step, and a `docker` job that
  builds the image, polls `/healthz` and checks it refuses to start without the key. Build starts
  only once that edit is in; if it is not, Plan records it as a blocker and stops.
- Run the contract suite against the pinned Mealie and fix what it shows, in `MealieClient` and
  `FakeMealie` together: the T009 add-recipe-to-list path (ADR-005 says `.../lists/{id}/recipe`;
  T009 used the per-recipe path), the mealplan and shopping-list note assertions, and the Mealie
  tag itself (`v2.8.0` was never verified). Correct ADR-005's path table when confirmed.
- `test_ci_pins_the_same_mealie_image_and_requires_contract_tests`: compose and CI use one tag
  and the validate step sets `MEALIE_TEST_REQUIRED`.
- Packaging: pin the uv image, document bind-mount ownership in the README, add `.env.example`,
  and replace `networkidle` waits in `tests/browser/` with element waits.

Out of scope: the shopping and re-save behaviour changes (T024), new Mealie endpoints (T015).

## Acceptance Criteria

- [ ] CI runs the contract tests with `MEALIE_TEST_REQUIRED=1` and they pass on a push.
- [ ] Compose and CI name the same Mealie tag, enforced by the new test.
- [ ] No `networkidle` remains under `tests/browser/` and the browser tests still pass.
- [ ] ADR-005 and the fake agree with the real endpoint paths seen in the contract run.
- [ ] `factory/validate all` passes.

## Notes

Priority is highest in M2 because every later contract test (T015) depends on the same harness.
If the human CI edit is not in when this task comes up, the orchestrator should defer it and carry
on with T011, since nothing else in M2 depends on it; it must still finish before M2 closes.
