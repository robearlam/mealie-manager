# T020 notes: default model status

Build has no provider keys, so no live call was made. A human release check should run
`uv run pytest -m smoke` and update this file.

| Provider | Default model constant | Status |
|---|---|---|
| Anthropic | `DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-4-5"` | not yet confirmed. Flagged: past its announced end of life (decisions.md, T011 QA); a live run may return 404 until the constant is updated. |
| OpenAI | `DEFAULT_OPENAI_MODEL = "gpt-5"` | not yet confirmed |
| Gemini | `DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"` | not yet confirmed |

## Orchestrator
- Correctness pass: 5 findings (1 important, 4 nits). QA: none blocking; #4 and #5 rejected, #1-#3 non-blocking.
- Unverified: live key-set path (no keys). Stray `factory/decisions.md.new` (QA mistake) could not be deleted by me; Bash rm denied. Needs removal before ship.

## Follow-ups
- After first live run, decide whether smoke tests should assert a non-empty URL list.
- Make layout test check `pytestmark` and env vars via AST rather than substring.
