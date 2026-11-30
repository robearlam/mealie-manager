# Human input for T022 (after the BUILD park)

1. **uv version:** `uv --version` in the dev environment reports **uv 0.13.10**. `ghcr.io/astral-sh/uv:0.13.10` exists (checked with `docker manifest inspect`). Pin the Dockerfile to `COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv`, with the one-line comment the plan asks for.
2. **`.env.example`:** written by a human at the repo root (agents can't write `.env*` files). It defines `MEALIE_MANAGER_SECRET_KEY=change-me`, a placeholder of 9 characters, under 32, so it can't be used unchanged, and a commented `MEALIE_MANAGER_DATA_DIR`. Commit it with the rest of the task. Edit it only if a test needs a different shape; if it does, record that in the build record.
