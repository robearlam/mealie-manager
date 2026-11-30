# T020 notes: default model status

Build has no provider keys, so no live call was made. A human release check should run
`uv run pytest -m smoke` and update this file.

| Provider | Default model constant | Status |
|---|---|---|
| Anthropic | `DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-4-5"` | not yet confirmed. Flagged: past its announced end of life (decisions.md, T011 QA); a live run may return 404 until the constant is updated. |
| OpenAI | `DEFAULT_OPENAI_MODEL = "gpt-5"` | not yet confirmed |
| Gemini | `DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"` | not yet confirmed |
