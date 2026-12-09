# T074 notes

- Plan, Build (3773400; validate all: 2029 passed, 48 skipped) and QA passed in one round.
- Correctness pass: 5 findings (4 nits, 1 pre-existing) passed to QA. QA gave Pass With Minor Issues, none blocking.
- I gave QA `review.md` as the artifact path instead of the `qa.md` that `next` expects. QA wrote both with the same content, and `advance` accepted it.

## Follow-ups
- version.py:63: "No commits yet." hides real git errors from `rev-parse HEAD`.
- version.py:82: the "no tag" fallback matches git's English stderr text.
- version.py:75 (pre-existing): `describe` uses the nearest tag, while `next` uses the highest. They can disagree on hotfix branches.
- Test fakes match exact git argument order and hard-code the PATH.
