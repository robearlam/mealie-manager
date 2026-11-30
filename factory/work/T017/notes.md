# T017 notes

- Plan, Build (5f5e06d, validate all green), QA: Pass With Minor Issues. Now at Ship.
- Correctness pass: 7 findings. QA confirmed 3 (low/medium, non-blocking), partly rejected 1 and 6, rejected 3 and 5.
- cooks=() and dropping all MealieApiError (incl. 5xx) are plan decisions, not defects.

## Follow-ups
Harden discovery:
- Drop a URL only on 400/404/422 from test_scrape; stop with a status on 5xx.
- Wrap `_discover` in create_plan/regenerate so unexpected errors become discovery-status.
- Move "Recipes from the web" / "extra option" into messages.py.
- Update factory/standards/design-standard.md (data-placement, data-placement-kind, discovery-status, suggestions); guard blocked Build.
- Optionally let `extend` update plan_keys.
