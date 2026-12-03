# ADR-016: Web suggestion target, cut-off classification replies and failure logging

Date: 2026-12-02

## Status

Accepted (RUN-2026-12-02-PROJECT-ARCHREV)

Amends ADR-007 (finder protocol and pipeline) and ADR-011 (batch size, failure flag and message).

Amended by ADR-020 (RUN-2026-12-03-PROJECT-ARCHREV): the finder also takes library dish names, and
dish names are a third classification step.

## Context

PRD 005 C2: the suggestion count is a target, reached with at most 3 web searches. C3: 200 ingredient
keys per request overflow the 8,192-token reply limit; cut-offs must be split and retried, the
ingredient failure needs its own message, and failures must be logged. C4 removes the
"Approximate plan" notice.

## Decision

**Finder.** `find_recipe_urls(ingredients, count, exclude_domains, exclude_urls=())`.
`build_prompt` lists the excluded URLs; none of the three search tools filters by URL.

**Search loop** (`SuggestionService.discover(plan_id, max_requests=1)`).
- Target = `suggestion_count + empty_slots`; 0 means no request.
- Make plan and Regenerate pass `max_requests=3`. Find more keeps 1 request and no shortfall.
- Each follow-up asks for `target - stored` and excludes every URL seen for this plan, including
  dropped ones. The app still drops repeats itself. An empty reply still counts as one request.
- Working state (claimed slots, seen URLs, stored count) carries across requests. Every surviving
  URL of a reply is kept, as today, even past the target.
- An `LlmError` or a run-stopping `MealieError` ends the loop, keeps what was accepted and reports
  that error, with no shortfall message.
- Otherwise, if `stored < target` after the third request: "Found <n> of <target> web recipes",
  joined after any auto-import notes.

**Cut-off replies.** New `LlmTruncatedError(LlmError)`. Each adapter's `_complete_text` raises it
before parsing: Anthropic `stop_reason == "max_tokens"`; OpenAI `status == "incomplete"` with
`incomplete_details.reason == "max_output_tokens"`; Gemini first candidate
`finish_reason == MAX_TOKENS`. `ClassificationService` catches it, halves the batch and retries each
half, down to one item; a single item still cut off is a failure of that step. This applies to
recipe and ingredient batches, and to a web suggestion's ingredient keys.

**Batches.** `INGREDIENT_BATCH_SIZE = 80` (was 200); recipes stay at 50. The reply format and strict
parsers are unchanged. Tests must not depend on the batch size to exercise splitting: the fake's
cut-off threshold is set below it where splitting is the point.

**Failure state.** `ClassificationResult.failed` becomes `recipes_failed` and `ingredients_failed`.
The run still ends at the first failure, so at most one is set. `plans.classification_failed` now
means the recipe step (or building the classifier); new bool `plans.ingredients_failed` (default
false, revision `0009`) gives "Couldn't sort some ingredients with <Provider>; shared ingredients may
be missed for now." Both render in `classify-notice`.

**Logging.** Wherever a service catches an `LlmError` from classification or web search, it logs one
warning: provider, model, step (`recipes|ingredients|web_search`) and the error class name. Never
the key, the exception's response body or reply text. Suggestion classification failures are logged
the same way and otherwise stay silent.

**Approximate plan.** The notice, its message constant and template text are removed. The planner
budget and `plans.exhaustive` stay.

## Consequences

- A run can cost up to 3 searches and take noticeably longer; the overlay (ADR-015) shows it.
- More, smaller ingredient requests on a first run; cached labels are never re-requested.
- Whether each provider signals a cut-off as assumed is only proven by the live smoke test.

## Alternatives Considered

- **Number the keys instead of echoing them:** smaller replies, but changes the parser, fake and
  adapter tests; a smaller batch plus splitting is enough.
- **Raise the token limit:** model-dependent and still unbounded by library size.
- **Loop until the target is met:** the PRD caps it at 3.
