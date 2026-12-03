# Change Intake — Increment 6

PRD: factory/prds/006-mealie-manager-review-fixes.md
Date: 2026-12-03

## Summary

The PRD fixes ten defects found in a code review at commit e9a2c0a, and tightens the fakes and tests that let them through. (C1) Suggestion servings are read from `recipeYield`. (C2) A search recorded as complete finds the best reuse. (C3) Auto-imports re-read the empty slots after each placement. (C4) **Find more** shows whenever AI is on. (C5) Nested brackets and `/` alternative measures are removed from ingredient lines. (C6) The default start date uses the server's local date. (C7) A key with a non-ASCII character is refused with a message. (C8) A completed import with a failed read-back is not reported as failed, and approving again finishes it. (C9) Recipes that missed the shopping list are retried. (C10) Suggestion cards highlight shared ingredients by canonical name. There are no new features and no stack changes. It is one milestone.

## Behaviour Changes

Every existing behaviour the PRD explicitly changes or removes, one row each:

| Change (quote the PRD) | Acceptance tests affected (AT-…) | What replaces them |
|---|---|---|
| C1: "when the preview has no `recipeServings` (missing or 0), servings come from `recipeYield`: the first whole number in it." | None superseded. | AT-011 gains the examples. `FakeMealie`'s test-scrape returns `recipeYield` and no `recipeServings` by default. AT-034 is not affected by this item. |
| C2: "a search the planner records as complete always returns a plan with the highest reuse score the library allows." | None superseded. | AT-024 gains the first example. The 3,000-library comparison is a unit test. |
| C3: "after each auto-import is placed, the run re-reads which slots are empty before choosing the next URL's target." | None superseded. | AT-012 gains the example. |
| C4: "**Find more** is shown on every plan while an AI provider with a model is linked, whether or not the plan has suggestions." | None superseded. | AT-010 gains the first example. |
| C5: "bracketed notes are removed whole, nested brackets included. An alternative measure written after the first one with a `/` ... is removed too." and "AT-034 `test_f33_plain_string_lines_become_a_suggestion` checks that the card's ingredients include exactly `chuck beef`". | AT-034 (`test_f33_plain_string_lines_become_a_suggestion` only) | The same test with the same setup. `assert "chuck beef" in doc.text("suggestion-ingredients")` becomes a check that one of the card's ingredient entries is exactly `chuck beef`. The title and count assertions, and `test_f33_a_page_with_only_blank_lines_is_still_dropped`, stay. |
| C6: "the default start date is tomorrow by the server's local date (the container's `TZ`)." | None superseded. | AT-002 gains the Sydney example. `test_f03_default_start_is_tomorrow` is unchanged. |
| C7: "a key with any non-ASCII character is refused before any request is made" with "The API key contains characters a key can't have. Paste the key again." | None superseded. | AT-001 and AT-029 gain the examples. |
| C8: "once Mealie has returned the new recipe's slug, the import counts as done and the slug is stored with the suggestion", with a new message, a read-back-only second **Approve**, auto-imports kept for review, and Deny refused. | None superseded. | AT-011 gains the example. A failed import request behaves as today. |
| C9: "Saving again adds every cooked recipe that hasn't reached the list yet, to the same list, even when every meal-plan entry is already in Mealie." | None superseded. | AT-006 gains the first example. |
| C10: "each card ingredient is compared by its canonical name, the same way the plan's reuse is worked out." | None superseded. | AT-025 gains the first example. |

The only existing assertion that changes is the one in AT-034. It gets stricter. No behaviour that an active test asserts is removed.

## New Behaviour

No new features. The fixes need the following.

- **C1:** `recipeYield` parsing (string or list of strings) in `clients/mealie.py`'s preview mapping. A unit test on the recorded reply asserts servings 6.
- **C7:** one new message, and an ASCII check on the Mealie key (**Test connection** and Save) and on every provider key (**Check key**, Save, **Change model** with a stored key).
- **C8:** a new Alembic revision for the suggestion's slug; the new message "Imported <title>, but couldn't read it back from Mealie: <error>. Approve again to finish"; a new `data-testid` for any new element.
- **C9:** a new Alembic revision recording which of a plan's recipes reached its list, with existing lists treated as complete.
- **Test support:** `FakeMealie` needs `recipeYield` (string or list, omitted when there are no servings), a way to time out a recipe read (it can only return a status today), and a way to fail adding one recipe to a list. The AT-002 Sydney example needs a controllable instant and time zone (`FixedClock` only holds a day at midnight UTC).
- **Environment:** the image honours `TZ` (add `tzdata` if needed), and `docker-compose.yml` sets `TZ` with a comment.

## Conflicts

1. **Cached ingredient names (C5).** The library cache stores ingredient keys and re-reads only recipes that changed in Mealie. Stored suggestions also keep their keys. The PRD does not ask for a re-read ("Plans made before the upgrade aren't re-planned or re-read"). Reading chosen: keep that. The new cleaning applies to recipes and previews read after the upgrade, so an unchanged library recipe keeps its old name until it is edited.
2. **Which recipes the list retry covers (C9).** "Every cooked recipe that hasn't reached the list" could include recipes whose meal-plan entry failed. Today only recipes with a saved entry go on the list. Reading chosen: keep that. A recipe joins the list once its entry is saved.
3. **Pre-upgrade plans (C9).** Today a plan with a list still adds recipes from newly written entries, and a plan whose list was never created creates it on the next save. Reading chosen: keep both. At migration, the saved recipes of a plan with a list are recorded as on it. Later writes are tracked like any other, so nothing already recorded is added again.
4. **Recipe swapped out and back (C9).** Today a recipe removed from a saved plan and later put back can be added to the list a second time. "A recipe already on the list is never added twice" covers this, so the record is per plan and is not cleared when a slot changes.
5. **Find more with nothing to search for (C4).** With the suggestion count at 0 and no empty slot, discovery makes no search. "It works as it does today", so the button shows and pressing it makes no request and shows today's response.
6. **Empty slots and pending suggestions (C3).** A slot targeted by a pending suggestion is not targeted again by the same run. Reading chosen: keep that. The re-read updates which slots are empty or leftovers, not which are claimed. The search target stays the figure worked out at the start of the run.
7. **Where the read-back message appears (C8).** Today approve and deny messages appear in the plan's status line (`suggestion-status`), not on the card. C8 says "the card says". Reading chosen: follow C8 and show it on that suggestion's card, for as long as the read-back is outstanding, with its own `data-testid`. Other approve and deny messages stay where they are.
8. **Servings of the imported recipe (C1).** Leftovers for an imported recipe use the servings in Mealie's recipe detail, not the preview. C1 says those rules "keep working as today". Reading chosen: `get_recipe` is unchanged and `recipeYield` is read only from the preview.

## Assumptions

- All "(assumed)" items in the PRD are accepted, and its message strings are used verbatim.
- C1: a non-string, non-list `recipeYield` gives no servings. A first number of 0 gives no servings. "4.5" gives 4.
- C5: a `/` is removed only when a quantity (with its unit or inch mark) follows it directly after the first measure. Other slashes, such as the fraction in `1/2` or "and/or", are left. Unbalanced brackets must not remove the ingredient name.
- C6: only the form's default start date moves to local time. `now()` and stored times stay UTC. "`TZ` not set" means the container default, UTC.
- C7: the check applies to the key actually about to be sent, including a stored one. Leading and trailing whitespace is trimmed first, as far as the forms already do so. The URL is not checked.
- C8: an auto-import with a failed read-back counts towards the run's suggestions, keeps its target slot claimed, and shows its message on the card. It is not counted as auto-imported until Approve finishes it. When Approve finishes it, the status becomes approved.
- C8: the usual placement rules apply on the second Approve, so a changed slot gives today's "has changed" message.
- C9: a retry that only adds to the list shows "Shopping list: <name>" without an entry count, which is today's message format for that case.
- C10: staples are still never highlighted, and the card still shows each ingredient's own text.

## Risks

- **Planner speed (C2).** A correct upper bound is looser or costlier, so more searches may hit the node or time budget. The performance test for 500 recipes (under 10 s) must still pass. A different pruning order may also change which of several tied plans a seed picks.
- **C2 scope.** The bound also involves leftover claims and avoided recipes (Regenerate). The random-library test should be checked to cover what "recorded as complete" includes.
- **Real Mealie's imported servings.** The review shows that previews carry only `recipeYield`. This intake did not verify that an imported recipe has `recipeServings` set in Mealie v2.8. If it does not, leftovers for imported recipes still do not happen, and the PRD does not ask to change that.
- **C8 states.** A pending suggestion with a slug is a new state. Deny, Regenerate, **Find more** and a later library refresh (which will now contain the recipe) must all handle it. If the recipe is deleted in Mealie before the second Approve, that suggestion can never finish.
- **Migrations (C8, C9).** Existing migration tests list table columns and will need updating. The C9 backfill must be right, or old lists get duplicates.
- **Time zone tests (C6).** Changing the process time zone in a test must be restored afterwards. `tests/unit/test_clock.py` assumes `today()` is the UTC date or later, which is not true for zones behind UTC.
- **Fake default change (C1).** Tests that rely on the fake preview's `recipeServings` will change behaviour if the parsing is wrong. Land the parsing and the fake together.
- **C4 template.** The button sits inside the suggestions section, which is rendered only when there are suggestions. Moving it must keep one `find-more` element and the status line.
