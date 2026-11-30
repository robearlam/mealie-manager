# T018 notes

- Build REV2: dc328e4 (code), b7dad30 (build record), d0de9b1 (AT-013 flagged enabled). validate all green, 1018 passed.
- Decision: advance refused because AT-013 was not `enabled = true`. Build set it, leaving the skip marker on `test_f09_imported_recipe_has_its_fetched_source_url` (needs T019). Not weakened.
- Correctness pass: 6 findings, passed to QA as carry-forwards to confirm or reject (outcome below).
  1. pages.py:296 deny returns 409 when Mealie is not connected, though deny is local-only (important).
  2. suggestion.py:155 approve has no guard between the status check and the write, so a double submit imports twice (important).
  3. suggestion.py:156 `create_from_url` and `get_recipe` share one try; a `get_recipe` failure leaves the suggestion pending with the recipe already in Mealie (important).
  4. suggestion.py:160 row committed approved before `_apply`; a non-Mealie error leaves it approved but unplaced (nit).
  5. suggestion.py:200 deny marks one row; other pending rows with the same URL stay approvable, and approve never checks the denied list (nit).
  6. settings.py:54 router-wide `set_denied_count` runs on every settings route (nit).

- QA outcome (Pass With Minor Issues, no blocking): findings 1-3 accepted as plan decisions D6 and Risks; findings 4-6 confirmed as Low non-blocking. QA also wrote a duplicate `qa.md` because of a Stop hook; `review.md` is the record.

## Follow-ups
- Harden suggestion review: catch unexpected exceptions in `_apply`; on approve, refuse a URL now in `denied_urls`; on deny, mark other pending rows with the same normalised URL; optionally drop the Mealie dependency from deny.
- T019 must remove the skip marker on `test_f09_imported_recipe_has_its_fetched_source_url`. The decomposition should have mapped it to T019, not T018.
