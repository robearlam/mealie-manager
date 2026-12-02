# Mealie Manager

A self-hosted companion web app for a Mealie v2 instance. It builds meal plans from your Mealie
library (fewest distinct ingredients, leftovers, a hard no-repeat window), optionally finds real
web recipes through an LLM's web-search tool (Mealie validates and imports them after you approve),
and saves the plan and a shopping list back to Mealie. It never invents recipes. One admin
password, no user accounts, one container, one SQLite file.

## Requirements

- Docker with Compose, or Python 3.12 and [uv](https://docs.astral.sh/uv/) for development.
- A Mealie v2 instance and an API token for it.

## Environment variables

| Variable | Required | Meaning |
|---|---|---|
| `MEALIE_MANAGER_SECRET_KEY` | yes | Random string of 32+ characters. Encrypts stored API keys. The app refuses to start without it. |
| `MEALIE_MANAGER_DATA_DIR` | no | Directory for the SQLite file. `/data` in the image. |

Everything else (Mealie URL, API keys, planning settings) is set in the app and stored in SQLite.

## Running with Docker Compose

Copy `.env.example` to `.env`, then set `MEALIE_MANAGER_SECRET_KEY` in it to a random string of
32+ characters (`python -c "import secrets; print(secrets.token_urlsafe(48))"`). `.env` is
git-ignored.

```
cp .env.example .env
docker compose up -d --build
```

Mealie is at http://localhost:9925 and Mealie Manager at http://localhost:8000. Open Mealie Manager,
set the admin password, then enter `http://mealie:9000` as the Mealie URL (the address inside the
compose network) and an API token created in Mealie.

Image only:

```
docker build -t mealie-manager .
docker run -d -p 8000:8000 -v manager-data:/data \
  -e MEALIE_MANAGER_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" \
  mealie-manager
curl http://localhost:8000/healthz
```

### Bind mounts

The container runs as uid 10001, so a host directory mounted at `/data` must be writable by that
user. A named volume needs nothing.

```
mkdir -p ./manager-data
sudo chown 10001:10001 ./manager-data
docker run -d -p 8000:8000 -v "$PWD/manager-data:/data" \
  -e MEALIE_MANAGER_SECRET_KEY="<your key>" \
  mealie-manager
```

## Allow-listed sites

A recipe suggested from a site on your allow list is imported into Mealie while the plan is being
generated, before you save the plan, and is placed in its slot when the no-repeat rule allows. If
you abandon or regenerate the plan, those imported recipes stay in Mealie; they are not rolled
back.

## Backup

All state is in the `/data` volume (`manager-data` in compose). Back that up together with the
secret key; the key is needed to read the stored API keys.

## Running the tests

```
uv sync --locked
uv run --locked playwright install chromium
factory/validate all
```

Contract tests run against a real Mealie and are skipped unless `MEALIE_TEST_URL` is set, for
example `MEALIE_TEST_URL=http://localhost:9925` with the compose Mealie. They log in as Mealie's
default admin and clean up what they create. CI sets `MEALIE_TEST_REQUIRED=1` so they cannot skip.

## Smoke tests

Smoke tests call the real LLM providers to confirm the default models and web-search tool shapes
still work. They make real, billed API calls (small ones), are run by hand, and never run in CI
or in `factory/validate all`.

```
ANTHROPIC_API_KEY=... OPENAI_API_KEY=... GEMINI_API_KEY=... uv run pytest -m smoke
```

A provider whose variable (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` or `GEMINI_API_KEY`) is unset is
skipped. A failure may mean a default model was retired or a tool shape changed: update the
constant in `src/mealie_manager/config.py` (and `tests/unit/test_llm_registry.py`) rather than
assuming an adapter bug.

`tests/smoke/test_plan_run.py` runs Make plan against a real Mealie and expects at least one web
suggestion. It also needs `MEALIE_SMOKE_URL` and `MEALIE_SMOKE_API_KEY`, and skips without them.
It makes billed calls, including classification of your Mealie library, and writes nothing to
Mealie.

```
MEALIE_SMOKE_URL=... MEALIE_SMOKE_API_KEY=... OPENAI_API_KEY=... uv run pytest tests/smoke/test_plan_run.py -m smoke
```
