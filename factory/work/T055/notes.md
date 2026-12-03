# T055 notes (orchestrator)

- Build: ccc97d0; `factory/validate all` passed (QA re-ran it and it passed too).
- Correctness pass: 3 findings. QA: 1 and 2 are spec questions (non-blocking, follow the plan's decisions); 3 (TZ undocumented) confirmed Low, non-blocking.
- QA's review is `qa.md`. `review.md` is a duplicate caused by the dispatch prompt naming the wrong file; ignore it.
- QA's two decision lines are appended to `factory/decisions.md`.
- Not verified: `docker build` (new `apt-get` line); CI's docker job is the first check.

## Follow-ups

- Surface stored bad keys: flag a stored non-ASCII Mealie or provider key on Settings page load, and say so on plan runs instead of silently skipping web search (needs a decision amending the T055 plan).
- Document `TZ` in the README env table, `docker run` examples (`-e TZ=Australia/Sydney`) and `.env.example`.
