# T002 notes

- Plan advanced; Build commit a5c1abd. I re-ran `factory/validate all`: PASS (87 passed, 66 skipped).
- Correctness pass ran (medium): 6 findings, all passed to QA as carry-forwards:
  1. auth.py:65 no login throttling (important)
  2. auth.py:34 /setup unauthenticated, first visitor claims admin (important)
  3. main.py:80 session cookie https_only=False, no Secure flag (important)
  4. repositories.py:33 replace_password_hash doesn't commit, unused (nit)
  5. security.py:33 hand-rolled HKDF, length>8160 ValueError (nit)
  6. security.py:53 Origin check vs Host breaks behind rewriting proxy (nit; Build flagged for T010 README)
  QA decides on each against the plan/PRD/ADRs.
- QA: Pass With Minor Issues (qa.md). #1 non-blocking Low; #2, #3 rejected as defects (spec/ADR-008 mandated); #4-#6 confirmed nits.

## Follow-ups
- "Auth hardening": login throttling, Secure cookie option, setup protection, proxy-aware origin check, password-change commit, HKDF length guard. Behaviour changes need an ADR-008 amendment first.
- T010 README: set the password before exposing the instance; use TLS; a Host-rewriting proxy makes POSTs fail with 403.
