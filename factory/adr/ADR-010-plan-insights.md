# ADR-010: Plan insights (summary, shared chips, suggestion savings)

Date: 2026-12-01

## Status

Accepted (RUN-2026-12-01-PROJECT-ARCHREV); inputs amended by ADR-012: the functions receive resolved (canonical-name) ingredient sets.

## Context

Increment 2 adds read-only displays: the plan summary bar (ingredients to buy, shared, from
leftovers), shared-ingredient chips with `×N`, a servings line on every recipe slot, and a
`suggestion-saving` line on suggestion cards. They need counts that nothing computes today.
ADR-006 defines ingredient keys, staples and normalisation; ADR-002 says `domain/` is pure and
imports point downward only. These displays must not alter planning, saving or suggestion
behaviour.

## Decision

**A new pure module `domain/insights.py`**, with no I/O, clock or randomness. It takes the plan's
slot states (kind, recipe id, servings, ingredient keys) and the staple set, and reuses
`ingredient_keys`, `staple_set` and the slot and suggestion models. It never re-normalises
and never duplicates planner logic.

- `plan_insights(slots, staples)` returns a frozen dataclass with:
  - `to_buy`: the count of distinct non-staple keys over recipe slots;
  - `shared`: the keys used by two or more cooked meals;
  - `shared_counts`: key to number of cooked meals using it (for the `×N` chips);
  - `leftovers`: the number of slots with kind `leftover`.
- `suggestion_saving(slots, staples, suggestion)` returns the signed change in distinct non-staple
  ingredients if the suggestion were placed in its slot: `new_to_buy - current_to_buy`. A
  suggestion with placement `none` returns 0. A replacing suggestion removes the keys only the
  replaced recipe needed. It reuses the existing placement logic in `domain/suggestions.py`.
- `format_saving(delta)` produces the exact text: `+N ingredient(s) to buy`,
  `−N ingredient(s) to buy` (minus is U+2212, written as `chr(0x2212)` or an escape) or
  `no change to the shopping list`, singular for 1.

**Counting rules.** "Cooked meals" are recipe slots only. Leftover and empty slots don't count.
A recipe in two slots is two cooked meals. Staples are excluded from every figure. The chip test
id is `shared-<key>` with the normalised key unchanged (so `shared-soy sauce`).

**Wiring.** `services/planning` (and the suggestion service for savings) call these functions when
building the view model. Routes pass the results to the `plan_grid` partial and suggestion
cards, so the figures refresh with every `#plan-grid` re-render (swap, clear, regenerate,
approve). The servings line (`serves S · cooking for P`, or `cooking for P` without servings) is
formatted in the template from existing slot data; `slot-note` is kept as is. Nothing is stored,
so there is no schema change.

## Consequences

- Examples in the PRD are unit-testable on the pure functions and then via acceptance tests.
- The figures are derived, so they can never disagree with the stored plan; the cost is a small
  recomputation per render, trivial against the plan size.
- The save service and planner are untouched, so AT-003 to AT-013 are not at risk from this logic.
- The planner's objective and the summary's to-buy count use the same keys and staples, so
  they agree by construction. A test should assert that agreement on a generated plan.

## Alternatives Considered

- **Compute in Jinja templates:** untestable and duplicates normalisation in the view layer.
- **Store the figures on the plan:** stale after edits and needs a migration; the PRD forbids data changes.
- **Add the counts to the planner's result:** couples display needs to the search and wouldn't cover
  manual edits or suggestion what-ifs.
