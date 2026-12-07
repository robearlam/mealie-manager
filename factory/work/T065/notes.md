# T065 notes

- Correctness pass (medium): 2 findings, both nits. QA ruled both non-blocking, no change needed
  (any-engine `--single-process`; removal of the unused `import pytest`).
- Not verified: `tests/browser` with `FACTORY_SANDBOX=1` against real Chromium. The sandboxed
  branch is shown only through the stand-in `launch_browser`; the first sandboxed run must prove it.

## Follow-ups

None.
