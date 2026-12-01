# T036 notes

- Build advance was first refused: Build edited the active AT-003 file (test_f04_shared_ingredients.py, docstrings). Sent back once; restored in d3b460a; accepted.
- Correctness pass: 4 findings. QA confirmed #1 (planner bound) and #4 (dead `reuse_score`), partly confirmed #2, rejected #3. All non-blocking. Verdict: Pass With Minor Issues.
- Not verified: `factory-verify headings` was not run by planner/build (no shell access); the state machine accepted the artifacts.

## Follow-ups
- Planner `totals` (planner.py ~247) must use the library-wide `name_weights`. Today it uses each recipe's own weights, so the upper bound can understate when one canonical name has mixed perishability, and the best plan can be pruned with exhaustive=True.
- Normalise trailing punctuation in canonical names before the staple check (ingredients.py ~77).
- `reuse_score` is used only by tests; wire it into insights or remove it.
- Spec question: the planned docstring reword in test_f04 was dropped because earlier acceptance files must not change.
