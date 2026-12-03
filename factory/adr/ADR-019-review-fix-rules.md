# ADR-019: Rules tightened by the code review fixes

Date: 2026-12-03

## Status

Accepted (RUN-2026-12-03-PROJECT-ARCHREV)

Amends ADR-005 (ingredient text, servings, fake), ADR-006 (default start date), ADR-007 (discovery
run state), ADR-012 (upper bound) and ADR-017 (preview servings).

## Context

PRD 006 C1, C2, C3, C5, C6 and C7 found places where an existing decision was too loose or the code
did not follow it. ADR-018 covers C8 and C9. C4 and C10 follow existing decisions.

## Decision

**Preview servings (C1).** Only in `_scrape_preview`: use `recipeServings`; if it gives none, take
the first whole number in `recipeYield` (a string, or the first list entry that holds a number).
Another type, no number or 0 gives none. `get_recipe` and `list_recipes` do not read `recipeYield`.
`FakeMealie`'s test-scrape sends `recipeYield` and no `recipeServings` by default.

**Upper bound (C2).** A name has one weight per planning call, the library maximum. A recipe's total
used by the bound is the sum of those library-wide weights, not of its own `resolve` weights. This
makes the bound admissible. "Highest reuse" is over the planner's search space, which is unchanged:
a cooked slot is left empty only when no recipe is allowed there; empties and avoided recipes still
rank before reuse. The brute-force unit test uses the same space. Node and time budgets are
unchanged.

**Discovery state (C3).** After an auto-import is placed, `SuggestionService` reloads the run's slot
states from the database and adds the imported recipe's names to `resolved`. It then re-applies the
virtual placements of the run's pending suggestions, except on a slot that is now a leftover. Claimed
slots and the target count are not recomputed.

**Ingredient text (C5).** For free-text lines only: remove innermost bracket pairs repeatedly until
none is left (an unmatched bracket never removes the rest of the line). After the first quantity and
unit, remove one `/ <quantity> [unit or "]` that follows directly; a unit may be ended by `/`. Other
slashes stay. Cached keys and stored suggestions are not re-read.

**Today (C6).** `Clock.today()` is the date in the process's local time zone (`TZ`);
`SystemClock.today()` derives it from `now()`. `now()` and stored times stay UTC. `FixedClock` is
unchanged. The image installs `tzdata` explicitly, and `docker-compose.yml` sets
`TZ: ${TZ:-UTC}` with a comment.

**Key characters (C7).** The services that resolve a key (`MealieSettingsService`,
`ProviderService`) refuse one that is not `str.isascii()` before they build any client, whether the
key was typed or stored. It is an ordinary failed check with the message "The API key contains
characters a key can't have. Paste the key again."

## Consequences

- A looser bound prunes less, so large libraries with AI labels may stop on a budget more often
  (`exhaustive=false`). The 500-recipe performance test still applies.
- A seed may now pick a different plan than before, where the old bound cut a better branch.
- Unchanged library recipes keep their old ingredient names until edited in Mealie.

## Alternatives Considered

- **A tighter bound that tracks which names can still repeat:** more state per node; not needed to be
  correct.
- **Per-recipe weights in the score instead:** changes how reuse is weighted, which is out of scope.
- **A `TZ` setting in the app's own config:** a second source for what the container already says.
- **Catching the header encoding error:** it happens in different places per SDK and gives no
  guarantee that nothing was sent.
