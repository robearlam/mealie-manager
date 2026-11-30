# T023 notes

- Build commit b0fbc49; I re-ran `factory/validate all` myself: pass (762 passed, 41 skipped).
- Correctness pass: 6 findings (medium). QA decisions: #1 real but non-blocking (spec question); #2 rejected (plan says problems + log only); #3-#6 low/nit.
- `src/mealie_manager/web/messages.py` is an empty stub; Build couldn't delete it. A human should run `git rm src/mealie_manager/web/messages.py`.
- QA overwrote `factory/decisions.md` by mistake and rebuilt it; its diff against HEAD is additions only (22 lines).

## Follow-ups
- "Library refresh polish": keep cached rows whose id is readable when the list entry is malformed; render `LibraryService.problems` on the plan page; reword the malformed-200 problem text; strip userinfo from the echoed unreachable URL; delete the `web/messages.py` stub.
