# Intake — Mealie Manager

Date: 2026-11-29

## Summary <!-- required -->

Mealie Manager is a self-hosted companion web app for a Mealie v2 instance. The user picks a start date, a number of days, the number of people and the meal slots (breakfast, lunch, dinner). They also pick where leftovers go. The app builds a meal plan from the Mealie library. It minimises the number of distinct ingredients to buy, uses leftovers, and enforces a hard no-repeat window based on Mealie's meal-plan history. Optionally, an active LLM (Anthropic, OpenAI or Gemini, API key only) is asked for URLs of real web recipes. Mealie's scraper validates the URLs. The user approves or denies each recipe in a review queue, and per-domain allow and deny lists apply. The app never invents recipes. The user can edit the plan, then save it to Mealie as meal-plan entries plus a new shopping list. There is a single admin password and no user accounts. Stack named in the PRD: Python 3.12, FastAPI, Jinja2 with HTMX, SQLite via SQLAlchemy and Alembic, httpx, the `anthropic`, `openai` and `google-genai` SDKs, pytest and Playwright, shipped as one Docker image with a docker-compose example. Delivery has two milestones. Milestone 1 is the library planner (features 1, 3, 4, 5, 9, 10, 11, 12). Milestone 2 is web suggestions (features 2, 6, 7, 8).

## Ambiguities <!-- required -->

- "Maximise waste" in the original notes versus minimise: the PRD already resolves this as minimise distinct ingredients. Chosen: minimise.
- Feature 4 says the plan is "never anything with C" for the 2-dinner example, while also saying ties are random. Chosen: the objective is the exact minimum of distinct non-staple ingredients over the allowed recipes, with seeded random tie-breaking. An exact or good-enough search is a design decision, not fixed here.
- Feature 6 says every plan "also suggests" web recipes even when the library fills every slot, but suggestions need an LLM. Chosen: with no LLM linked, suggestions are skipped silently and the UI shows the "Link an AI provider..." message.
- Feature 6, suggestions that "lower the distinct-ingredient count are shown as a swap for a specific slot". Chosen: suggestions are only proposed or shown when they would improve the plan or fill an empty slot. The suggestion count (0-10) is a cap on how many are proposed.
- Feature 6 versus 7: the preview uses Mealie's test-scrape endpoint, but feature 6 says Mealie's create-from-URL is used to validate. Chosen: validation and preview both use test-scrape (nothing written to Mealie). Create-from-URL is used only on approval or for allow-listed domains.
- Allow-listed domains are "imported straight away" when suggested. Chosen: import happens at suggestion time, after the deny check and the test-scrape check, and before the user saves the plan. These imports are not rolled back if the plan is never saved.
- Feature 5, leftover portions: each leftover slot consumes `people` portions, used at most 1 day later. Chosen: a recipe yields at most one leftover slot (the day after cooking). Surplus is dropped, even with servings of 6 or more and 2 people.
- Leftovers "same meal next day" when the next day lacks that slot, or the cooked slot is the last day. Chosen: no leftover slot is created. Leftover "next day's lunch" after a last-day dinner is likewise not created.
- Leftovers from a breakfast or lunch recipe under "next day's lunch". Chosen: any cooked slot can feed next day's lunch.
- Leftover slots and slot counts: the example says 3 days with 2 meals gives 6 slots. Chosen: leftover slots replace cooked slots, so the slot count is unchanged and fewer recipes are needed.
- Feature 12 window: "in the window before the start date". Chosen: for N days, history covers start-N through start-1. Example check: a plan starting 2026-12-15 with N=14 and an entry on 12-05 (10 days before) is blocked. An entry on 11-30 (15 days before) is allowed. Within the plan, a recipe cooked on day 1 can be cooked again on day 1+N (the day 8 example for N=7).
- Whether "servings" of a recipe is Mealie's `recipeServings` or `recipeYield`. Chosen: `recipeServings` (numeric), with a missing or zero value treated as equal to `people`.
- Shopping list for recipes where servings differ from people: no scaling is done. The recipe's ingredients are added as-is.
- Feature 11 "every page and API route except login" also needs the first-run set-password page and static assets reachable without a session. Chosen: those are exempt, and the health check endpoint, if any, is also exempt.
- "Admin password" is a single shared password with a session cookie. Chosen: no username.
- Deny list "remembers its URL" is a denied-URL list. Chosen: URLs are normalised (scheme, host case, trailing slash, tracking params) before comparison. The PRD doesn't say how.

## Assumptions <!-- required -->

- All "(assumed)" items already in the PRD are accepted as written (ranges, defaults, matching rules, no rollback, no scaling, browser support, performance target).
- Mealie v2 REST endpoints are used as documented for a pinned v2 release: recipes list and detail, household meal-plan and shopping-list endpoints, add-recipe-to-list, and the scrape-by-URL and test-scrape endpoints. Exact paths and payloads are taken from the pinned image's OpenAPI.
- Mealie API keys are long-lived API tokens created in the Mealie user profile.
- The recipe list is fetched once per plan generation (with paging) and cached for that request only. Full recipe details are fetched as needed for ingredients and servings.
- Staples are matched case-insensitively against the same normalised ingredient name used for overlap.
- Ingredient names are compared after trimming and lowercasing. No stemming or synonym handling, so "pepper" and "peppers" differ unless Mealie parses them to the same food.
- The plan is held in app state (SQLite) between generation, review and save, because the user can edit it.
- A generated plan is not persisted to Mealie until the user presses save. Saving twice creates a second shopping list (no idempotency).
- Timezone: dates are calendar dates in the server's local timezone. "Tomorrow" is derived from that.
- The Docker image runs as a single process with a single worker. SQLite is accessed from one container only.
- `MEALIE_MANAGER_SECRET_KEY` is required at startup, and the app refuses to start without it. Encryption is symmetric (e.g. Fernet-style). Rotating the key invalidates stored keys.
- Session cookies are signed with a key derived from the secret key, and are HttpOnly, with a reasonable expiry.
- Default LLM model names are constants in configuration and are chosen at build time. They are editable per provider in the UI.
- The LLM is asked to return only URLs, in a structured format. Anything else in the reply is discarded.
- Web fetches by the app itself are not needed, because Mealie's test-scrape does the fetching. "The app fetches each page" is satisfied by that call.
- HTTP timeouts and a small retry policy are applied for Mealie and LLM calls.
- English only UI, metric or imperial units are whatever Mealie returns.

## Risks <!-- required -->

- Needs a Mealie v2 instance, which is not guaranteed on this machine. CI must run a pinned Mealie v2 Docker image as a service container, and tests must create the admin user and API token through its API. This requires Docker on the build machine and in CI. Mealie's setup and auth endpoints can change between v2 minor versions, so pin the version.
- Mealie API surface may differ across v2.x and later. "v2.x and later" is untestable beyond the pinned version, so later versions may break silently.
- Mealie's test-scrape and create-from-URL endpoints make outbound web requests. CI forbids real outbound requests, so these must be mocked or stubbed. Real Mealie in CI cannot scrape real pages, so a local fixture web server (reachable from the Mealie container) may be needed for integration tests. This is a design question.
- No real LLM keys exist in CI. Provider SDKs and their web-search tools must be mocked. The real tool shapes (Anthropic web search tool, OpenAI web search tool, Gemini Google Search grounding) change often, and the live smoke test needs the user's own keys.
- Model names for "current" Claude Sonnet, GPT and Gemini Flash must be chosen at build time. Names may be stale or unavailable to a given account, and that is only caught by the manual smoke test.
- Optimisation: choosing slots to minimise distinct ingredients with a hard no-repeat constraint is a combinatorial problem (a set-cover-like objective). It must finish under 10 seconds for 21 slots over 500 recipes, so a heuristic may not hit the exact minimum in the PRD examples. The PRD's examples expect exact results on small libraries.
- Leftover placement interacts with the optimiser (a recipe with surplus servings frees a later slot). The PRD doesn't say whether leftovers should be preferred when choosing recipes.
- Ingredient comparison quality depends on how many Mealie recipes have parsed foods. Unparsed text fallback is crude and can give poor overlap.
- Fetching full details for up to 500 recipes may be slow against Mealie. The 10 second target may need bulk endpoints or caching, and the PRD excludes only web search time.
- Partial failure on save, with no rollback, can leave duplicate or incomplete entries on a retry.
- Allow-listed auto-import writes to Mealie before the plan is saved or reviewed, which could surprise the user. A mis-typed allow entry imports recipes without review.
- Secrets handling: API keys are stored encrypted, but losing or changing `MEALIE_MANAGER_SECRET_KEY` makes stored keys unreadable. The app must handle that case gracefully.
- Playwright browser tests need browsers installed locally and in CI, which adds build weight.
- Safari and mobile browser support is claimed but can only be tested through Playwright's WebKit engine, and not on real devices.
- HTMX with server-rendered templates and no JS build is fine, but the plan edit interactions (swap, clear, regenerate) need careful partial rendering.
- SSRF and abuse: user-entered Mealie URLs can point at internal addresses. This is expected for self-hosting, but worth noting. Denied-URL handling must not fetch denied domains at all.

## Questions for the Checkpoint

1. Should an allow-listed domain's recipe be imported at suggestion time (before the user saves the plan)? Default: yes, as the PRD says, and leave it in Mealie even if the plan is never saved.
2. For the no-repeat window of N days, confirm that history covers the N days immediately before the start date (start-N to start-1) and that the same recipe can recur exactly N days later within a plan. Default: yes.
3. Should the optimiser prefer recipes that produce usable leftovers (to reduce cooking), or only minimise distinct ingredients? Default: only minimise distinct ingredients. Leftovers are applied after selection, with no extra weight.
4. Which pinned Mealie v2 version should CI and development target? Default: the latest stable v2.x release at build time, pinned by digest.
5. For CI integration tests that need Mealie to scrape pages, is a local fixture web server acceptable, with Mealie's outbound requests pointed at it? Default: yes, and pure mocks are used for everything else.
6. Should the app refuse to start without `MEALIE_MANAGER_SECRET_KEY`, or generate one into the data volume? Default: refuse to start with a clear error.
7. Should saving the same plan twice be blocked or warned about? Default: warn, and allow creating a second shopping list.
8. Are the PRD's "(assumed)" items all accepted as stated? Default: yes.
