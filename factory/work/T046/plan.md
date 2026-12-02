# T046 plan: Classification batches, failure message and logging

Run: RUN-2026-12-02-T046-PLAN. Task: `factory/backlog/tasks/T046-classification-batches-and-logging.md`.
Binding: ADR-016 (also ADR-011, and ADR-015 for the `discovery_status` column).

## Goal

Ingredient classification finishes on a real library: a reply cut off at the token limit is split
and retried. A failure of the ingredient step has its own message on the plan page, and each
classification failure writes one warning to the app log without any secret or reply text.

## Acceptance Criteria

PRD acceptance test: **AT-036** (`tests/acceptance/test_f35_ingredient_batches.py`). AT-028
(`test_f27_classification.py`) must pass unchanged.

1. All three adapters raise `LlmTruncatedError` from `_complete_text`, before parsing, on:
   Anthropic `stop_reason == "max_tokens"`; OpenAI `status == "incomplete"` with
   `incomplete_details.reason == "max_output_tokens"`; Gemini first candidate
   `finish_reason == MAX_TOKENS`. Normal replies behave as today.
2. A cut-off recipe batch, ingredient batch or suggestion key request is halved and each half
   retried, recursively. Each successful piece is stored and committed.
3. A single item still cut off fails its step after that one request. No loop.
4. `INGREDIENT_BATCH_SIZE == 80`; `RECIPE_BATCH_SIZE` stays 50.
5. 359 keys with a cut-off above 100 or above 25 keys: all labelled, no `classify-notice`, and
   the next plan makes no ingredient request.
6. Ingredient-step failure (create and regenerate): `classify-notice` reads exactly
   "Couldn't sort some ingredients with <Provider>; shared ingredients may be missed for now.",
   the recipe message is absent, and the plan is still filled.
7. Recipe-step failure (including an unbuildable classifier): the run ends, no ingredient request
   is made, and only today's message shows.
8. The flag persists on the plan (a later `GET /plans/{id}` shows it) and a successful Regenerate
   clears it.
9. Each classification failure logs exactly one WARNING with provider id, model, step
   (`recipes|ingredients`) and error class name. No key, exception message, traceback, response
   body or reply text. A split that succeeds logs nothing.
10. A suggestion classification failure is logged the same way and stays silent in the UI.
11. Revision `0009` adds `plans.ingredients_failed` (bool, not null, default false) and
    `plans.discovery_status` (nullable text); existing plans survive the upgrade.
12. The notice looks like the existing status message on the plan page at desktop and phone width.
13. `factory/validate all` passes.

## Design

### Data model

- `Plan.ingredients_failed: Mapped[bool]`, `Boolean`, `nullable=False`,
  `server_default=false()`.
- `Plan.discovery_status: Mapped[str | None]`, `String`, `nullable=True`. Schema only; nothing
  reads or writes it in this task (T050 does).
- New `db/migrations/versions/0009_ingredients_failed_discovery_status.py`, `revision = "0009"`,
  `down_revision = "0008"`, using `op.batch_alter_table("plans")` as `0008` does; downgrade drops
  both columns.

### Interfaces

`clients/llm/base.py`:

```python
class LlmTruncatedError(LlmError):
    """The reply was cut off at the output token limit."""

    def __init__(self, provider_name: str) -> None:
        super().__init__(f"{provider_name} cut off its reply")
```

`services/classification.py`:

```python
@dataclass(frozen=True, slots=True)
class ClassificationResult:
    meal_fit: ...                       # unchanged
    ingredients: ...                    # unchanged
    recipes_failed: bool = False        # replaces `failed`
    ingredients_failed: bool = False

def _split_on_cut_off[T](items: Sequence[T], request: Callable[[Sequence[T]], None]) -> None:
    """Call ``request``; on LlmTruncatedError halve and retry each half, down to one item."""
```

The helper catches only `LlmTruncatedError`. With `len(items) <= 1` it re-raises; otherwise it
splits at `len(items) // 2` and recurses, first half first. Any `LlmError` it lets out ends the
step.

### UI

No template or CSS change. `partials/plan_grid.html` already renders `classify_text` in
`<p role="status" data-testid="classify-notice">`, styled by `[role="status"]` in `app.css`
(the design's info status: `--ink` on `--surface-sunk`). `plan-review.png` shows no classification
notice, so the existing component is the match.

- `messages.py`, beside `CLASSIFY_FAILED`:
  `CLASSIFY_INGREDIENTS_FAILED = "Couldn't sort some ingredients with {name}; shared ingredients may be missed for now."`
  (wrap to 100 columns).
- `web/routes/pages.py` `_render_plan`: with a `provider_name`, pick `CLASSIFY_FAILED` if
  `plan.classification_failed`, else `CLASSIFY_INGREDIENTS_FAILED` if `plan.ingredients_failed`,
  else `None`.

### Logging

`logger = logging.getLogger(__name__)` in `services/classification.py`, and one private method
used by every failure site:

```python
logger.warning(
    "Classification failed: provider=%s model=%s step=%s error=%s",
    self._providers.active_name(), self._providers.active_model(), step, error,
)
```

`step` is `"recipes"` or `"ingredients"`; `error` is `type(exc).__name__`. Never use
`logger.exception`, `exc_info` or `str(exc)`. No logging configuration changes (T047 logs the
same way).

## Approach

Affected files:

| File | Change |
|---|---|
| `clients/llm/base.py` | add `LlmTruncatedError` |
| `clients/llm/anthropic.py`, `openai.py`, `gemini.py` | cut-off check in `_complete_text` only |
| `services/classification.py` | batch size, split helper, two flags, logging |
| `services/planning.py` | store and expose both flags; `PlanView.ingredients_failed: bool = False` |
| `db/models.py`, new revision `0009` | two columns |
| `db/repositories.py` | `PlanRepository.add` and `set_classification_failed` take `ingredients_failed` |
| `messages.py`, `web/routes/pages.py` | second message |
| `tests/fakes/fake_llm.py` | `cut_off_above`, `fail_ingredients` |
| `factory/backlog/acceptance.toml` | AT-036 `enabled = true` |

(Source paths are under `src/mealie_manager/`.)

**Adapters.** Check the response after the `try` block and before reading the text.

- Anthropic: `if response.stop_reason == "max_tokens": raise LlmTruncatedError(PROVIDER_NAME)`.
- OpenAI: `response.status == "incomplete"` and `response.incomplete_details is not None` and
  `.reason == "max_output_tokens"`. Another incomplete reason falls through as today.
- Gemini: `response.candidates` non-empty and
  `response.candidates[0].finish_reason == types.FinishReason.MAX_TOKENS`.

`find_recipe_urls` is not changed in any adapter. Token limits, prompts and parsers are unchanged.

**Service, library run.**

- `_recipe_batch` and `_ingredient_batch` keep their request, upsert and commit as the body of the
  `request` callable passed to `_split_on_cut_off` (they return `None` and let errors out). Each
  leaf therefore commits on its own, with no write transaction open across the next request, and
  the `date_updated` map is built from the sub-batch.
- `_run` wraps each call in `try/except LlmError`, logs with the step, and returns the failed step
  (`"recipes"`, `"ingredients"` or `None`) at the first failure.
- `classify()` maps that step to the two flags. A classifier that cannot be built sets
  `recipes_failed` and logs step `recipes`: with the exception's class name when `LlmError` is
  raised, and `error=NoClassifier` when `providers.classifier()` returns `None`.
- `_result` takes the two flags as keyword arguments (default `False`; `labels()` passes none).

**Service, suggestion.** `classify_suggestion` keeps its current order and never raises.

- `_suggestion_meals`: the request is one item, so a cut-off is simply an `LlmError`; log step
  `recipes`.
- Missing keys: go through `_split_on_cut_off` (upsert and commit per leaf); on `LlmError` log
  step `ingredients`. Labels from successful pieces are returned by `_known`.
- Unbuildable classifier: log as in `classify()`, return as today.

**Planning.** `create` and `regenerate` pass `labels.recipes_failed` as `classification_failed`
and `labels.ingredients_failed` as `ingredients_failed`. `set_classification_failed(plan_id,
failed, ingredients_failed)` writes both, so Regenerate clears a stale flag. `get` copies
`plan.ingredients_failed` into `PlanView`.

**Fake** (`FakeClassifier`, contract in the AT-036 module docstring):

- fields `cut_off_above: int | None = None`, `fail_ingredients: bool = False`;
- in `_attempt`, after the request is logged and after the existing model and `fail` checks, and
  only for `kind == "ingredients"`: `fail_ingredients` raises `LlmUnavailableError`; else
  `len(items) > cut_off_above` raises `LlmTruncatedError`.

## Slices

1. `LlmTruncatedError`, the three adapter checks and their tests.
2. `FakeClassifier` fields and `tests/unit/test_fake_classifier.py` cases.
3. Revision `0009`, ORM columns and migration tests.
4. `ClassificationService` (batch size, splitting, flags, logging) together with `planning.py` and
   `repositories.py`, since renaming `failed` touches all of them; service tests.
5. Message and `pages.py`; plan route tests.
6. Remove the three `@pytest.mark.skip` lines in `test_f35_ingredient_batches.py` (keep
   `import pytest`; it is still used by `parametrize`), set AT-036 `enabled = true`, run
   `factory/validate all`.

## Test Plan

| Criteria | Tests |
|---|---|
| 1 | `tests/integration/test_llm_{anthropic,openai,gemini}.py`: for both `classify_recipes` and `classify_ingredients`, a cut-off reply carrying otherwise valid JSON raises `LlmTruncatedError` (proves it precedes parsing). OpenAI also: `incomplete` for another reason with valid JSON still parses. Follow each file's existing mock transport. |
| 2, 3 | `tests/integration/test_classification_service.py`: ingredient split with `cut_off_above` small (assert request sizes and all keys stored); recipe split by wrapping `classify_recipes` to raise above N; always cut off with 1 item gives exactly 1 request and the step's flag; with several items the request count is finite; a half stored before a later failure stays stored. |
| 4 | Same file: rename `test_batches_hold_at_most_50_recipes_and_200_keys` (drop "200"); turn `test_201_keys_...` into 81 keys giving `[INGREDIENT_BATCH_SIZE, 1]`, and assert the constant is 80. |
| 5 | AT-036 `..._every_key_is_labelled_...` (limits 100 and 25). |
| 6 | AT-036 `..._has_its_own_message`; `tests/integration/test_classification_plan.py`: notice persists on `GET /plans/{id}`, Regenerate sets it and a later working Regenerate clears it. |
| 7 | `test_classification_service.py`: update existing `.failed` assertions to `recipes_failed is True` and `ingredients_failed is False` (success cases: both `False`); recipe failure makes no ingredient request. AT-028 unchanged. |
| 8 | `test_classification_plan.py`, as in 6. |
| 9 | AT-036 `..._logged_without_the_key`; service tests with `caplog`: one record per failure with all four fields for each step, unreadable stored key logs `NoClassifier`, a successful split logs nothing, neither `KEY` nor the exception message appears. |
| 10 | Service test: `classify_suggestion` with `fail=True` returns as today and logs a `recipes` and an `ingredients` warning; suggestion keys split under `cut_off_above=1`. |
| 11 | `tests/integration/test_migrations.py`: add both columns to `EXPECTED["plans"]`; change the three `"0008"` head assertions to `"0009"`; new `test_0009_...` upgrading a `0008` database holding a plan, which reads `ingredients_failed = 0`, `discovery_status IS NULL`. `test_no_autogenerate_diff` covers the ORM match. |
| 12 | QA views a plan with the notice at about 1280px and 390px: same status style, no overflow. |
| 13 | `factory/validate all`. |

Existing validation and auth route tests are enough; no route is added.

## Risks

- The cut-off signals are assumed from the SDKs; only the live smoke tests prove them (ADR-016).
  Build should confirm the attribute names against the installed SDK types (mypy will help).
- A model that spends its whole output budget before answering is cut off even for one item. This
  costs one request per level of the split down to the first single item, then ends the run.
- The adapter test fixtures may omit fields (for example Gemini `candidates`); the checks must
  tolerate missing or `None` values.
- AT-036 builds 359 keys; the library has 36 recipes, so only the ingredient step splits. Recipe
  splitting is covered by integration tests alone.

## Decisions

- A classifier that cannot be built because `classifier()` returns `None` is logged with `error=NoClassifier` and step `recipes`: the PRD wants every failure logged, and there is no exception class to name.
- The log names the provider id (`anthropic`), not the display name: it matches the T047 web-search log.
- If both failure flags were ever set, the recipe message wins: ADR-016 says at most one is set, and `classify-notice` holds one message.
- A suggestion whose meal request fails still requests its ingredient labels, and may log twice: this keeps today's behaviour with one warning per failure.
- Suggestion keys are split on a cut-off but not pre-batched at 80: ADR-016 asks only for splitting there.
- The first single item still cut off ends the step at once, without trying its siblings: the run already ends at the first failure.
- The mockup criterion is met by the existing status component with no markup or CSS change: `plan-review.png` shows no classification notice.
