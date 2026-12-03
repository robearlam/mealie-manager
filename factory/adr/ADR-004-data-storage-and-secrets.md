# ADR-004: Data, storage and secrets

## Status

Accepted (RUN-2026-11-29-PROJECT-ARCH); amended by ADR-011 (RUN-2026-12-01-PROJECT-ARCHREV): `app_settings.active_provider` and `llm_providers.model` are dropped, `llm_providers.chosen_model`, `recipe_cache.tags`, `plans.classification_failed`, `recipe_classifications` and `ingredient_classifications` are added, and at most one `llm_providers` row exists. ADR-015 and ADR-016 add `plans.discovery_status` and `plans.ingredients_failed`. Amended by ADR-018 (RUN-2026-12-03-PROJECT-ARCHREV): `suggestions.imported_slug`, `suggestions.readback_error` and `plans.listed_recipe_ids`.

## Context

All state lives in one SQLite file on a mounted volume, accessed by one process. The PRD names
SQLAlchemy and Alembic. Mealie and LLM API keys must be encrypted at rest with a key from
`MEALIE_MANAGER_SECRET_KEY` and only their last 4 characters shown. A generated plan must
survive between generation, review, editing and save. Plan generation must finish in under
10 s for 500 recipes.

## Decision

**Engine.** SQLAlchemy 2.0 ORM with typed `Mapped[...]` columns, sync `Session`,
`sessionmaker(expire_on_commit=False)`. SQLite file at `<data_dir>/mealie-manager.db`,
`data_dir` from `MEALIE_MANAGER_DATA_DIR` (default `/data`). On connect:
`PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`. One session per request via a FastAPI
dependency; services commit, routes never touch the session directly.

**Migrations.** Alembic, scripts in `src/mealie_manager/db/migrations/` (shipped in the
package). `create_app()` runs `alembic upgrade head` programmatically at startup. Every schema
change is a new revision generated with `uv run alembic revision --autogenerate` and reviewed by
hand. `tests/integration/test_migrations.py` upgrades an empty file to head and asserts no
autogenerate diff against `Base.metadata`.

**Tables** (names are binding; columns may be added by later migrations):

| Table | Key columns |
|---|---|
| `app_settings` | single row `id=1`: `admin_password_hash`, `mealie_base_url`, `mealie_api_key_enc`, `active_provider` (nullable), `no_repeat_days` (int, default 14), `suggestion_count` (int, default 3), `staples` (JSON list, default salt, pepper, black pepper, olive oil, vegetable oil, water) |
| `llm_providers` | `provider` PK (`anthropic`\|`openai`\|`gemini`), `api_key_enc`, `model` |
| `site_rules` | `domain` PK (lower-case, no `www.`), `rule` (`allow`\|`deny`) — one row per domain enforces "one list at a time" |
| `denied_urls` | `url` PK (normalised, ADR-007), `denied_at` |
| `recipe_cache` | `mealie_id` PK, `slug`, `name`, `servings` (nullable int), `org_url`, `date_updated`, `ingredient_keys` (JSON list) |
| `plans` | `id` PK, `created_at`, `start_date`, `days`, `people`, `meals` (JSON), `leftovers` (`next_day_lunch`\|`same_meal`\|`none`), `seed`, `status` (`draft`\|`saved`\|`partial`) |
| `plan_slots` | `id` PK, `plan_id` FK, `date`, `meal`, `kind` (`recipe`\|`leftover`\|`empty`), `mealie_recipe_id`, `recipe_name`, `leftover_of_slot_id` FK self, `save_status` (`pending`\|`saved`\|`failed`), `save_error`, unique (`plan_id`,`date`,`meal`) |
| `suggestions` | `id` PK, `plan_id` FK, `url`, `domain`, `status` (`pending`\|`approved`\|`denied`\|`auto_imported`), `title`, `servings`, `ingredients` (JSON), `target_slot_id` FK nullable, `placement` (`fill`\|`swap`\|`none`), `mealie_recipe_id` |

Enumerated columns are `str` columns validated by Python `StrEnum`s in `domain/models.py`.
Dates are stored as ISO `DATE`; timestamps as UTC.

**Recipe cache.** `library_service` lists recipes page by page (`perPage=100`) and fetches
full detail only for recipes whose `dateUpdated` differs from the cache, with up to 8 concurrent
detail requests (a `ThreadPoolExecutor`). Deleted recipes are removed from the cache. The cache is
refreshed at the start of each plan generation; planning itself reads only the cache.

**Secrets.**
- `MEALIE_MANAGER_SECRET_KEY` is required (any string of at least 32 characters). Missing or
  short: the app refuses to start with a clear message (intake question 6 default).
- Two keys are derived with HKDF-SHA256: info `mealie-manager/fernet` → Fernet key for API keys;
  info `mealie-manager/session` → session cookie signing key.
- `security.encrypt(str) -> str`, `security.decrypt(str) -> str`; `InvalidToken` raises
  `SecretUnreadableError`, which the UI shows as "Stored key can't be read (secret key
  changed) — enter it again". Keys are never rendered; templates get `mask(key)` →
  `••••abcd`.
- Admin password: argon2id via `argon2-cffi` `PasswordHasher()` defaults.

## Consequences

- One file to back up; WAL adds `-wal`/`-shm` files next to it on the same volume.
- Rotating the secret key invalidates stored API keys and sessions, not the password hash.
- Cache makes repeat generations fast; the first generation on a large library is bounded by
  Mealie's detail endpoint speed.

## Alternatives Considered

- **Plain `metadata.create_all` without Alembic:** PRD names Alembic; upgrades of shipped
  containers need migrations.
- **Key-value settings table:** flexible but untyped; a single typed row is simpler.
- **Holding the plan in the session cookie or memory:** lost on restart, cookie too small.
- **Fetching every recipe detail on every generation:** simplest, but 500 sequential requests
  risk the 10 s target.
- **Using the secret key directly as a Fernet key:** forces a specific base64 format on users;
  HKDF accepts any strong string.
