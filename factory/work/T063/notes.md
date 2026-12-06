# T063 notes

- Plan avoided T061's failure: find_recipe_urls / RecipeUrlFinder / build_prompt / FakeUrlFinder untouched; avoid_dishes is T064's.
- Build 9c4cf21, `factory/validate all` green (1902 passed, 22 skipped). AT-055 enabled.
- Correctness pass (/code-review medium): 7 findings. QA rejected #4, accepted the rest as non-blocking spec questions or low issues; verdict Pass With Minor Issues.

## Follow-ups
- QA's candidate follow-up (needs an ADR-020 amendment first): dish-name normalisation (accent/punctuation folding), adding stored-for-review suggestions to the run's dish set, and avoiding repeat dishes requests for recipes the model leaves unnamed. See factory/work/T063/qa.md.
