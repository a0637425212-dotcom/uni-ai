# Architecture

```
 chatgpt.com / claude.ai                      dashboard (Next, :3001)            website (static export)
 ┌──────────────────────┐                     ┌────────────────────────┐         ┌──────────────────┐
 │ content script        │  chrome.runtime    │ browser ──► /api/auth/* │         │ apps/web/out     │
 │ (closed shadow root)  │ ─────────────────► │          ──► /api/uni/* │         │ no API calls     │
 │ UNI button + drawer   │                    │   (BFF, httpOnly        │         └──────────────────┘
 └──────────────────────┘                     │    cookies, allowlist)  │
 side panel / popup ──► background worker     └───────────┬────────────┘
                         (holds tokens)                   │ Bearer token, server side
                               │ Bearer token             ▼
                               └──────────────►  FastAPI (apps/api, :8000) ──► NVIDIA API / Anthropic (server keys)
                                                 SQLite (dev) / Postgres (prod)    or local engine
```

## Packages

| Package | Role |
|---|---|
| `@uni/design-tokens` | Colour, type, radius and motion tokens as TS and CSS custom properties (`tokens.css`, Tailwind 4 `theme.css`). A test keeps the two in sync |
| `@uni/ui` | React primitives (Button, Panel, Badge, Skeleton, EmptyState…) and `OptimizePanel` / `OptimizationResult`, shared by extension and dashboard |
| `@uni/shared` | Engine request/response types and a typed API client |
| `@uni/integrations` | Platform registry: supported (ChatGPT, Claude) and planned providers. The DOM adapters themselves live in `apps/extension/src/content/adapters` |
| `@uni/analytics` | Event names; no third-party tracker is wired |
| `@uni/mcp-client` | Empty for now. The MCP Hub client lives in the API (`app/mcphub`), so tokens and the SSRF guard stay server side |

## API (`apps/api`)

- `app/main.py`: app factory, CORS (web, dashboard and configured `chrome-extension://` origins), error envelope `{"error":{"code","message"}}`.
- `app/routers/auth.py`, `/v1/auth/*`: signup, login, refresh (rotating refresh tokens bound to a device row; reuse of a rotated token revokes the device), logout, me, verify-email, resend-verification, password forgot/reset, pair. `/v1/devices/*`: pair-code, list, revoke.
- `app/routers/account.py`, `/v1/me/*`: profile, skill preferences, history (search, favourites, paging, delete), usage, export, delete account.
- `app/routers/subscriptions.py`, `/v1/me/subscriptions`: subscriptions the user enters (consumer plans and API billing kept apart), per-currency monthly and yearly totals (never converted), next renewal and a 12-month calendar, reminders, and insights (duplicates, possibly underused, missing dates), each with its evidence and limits. `app/catalog.py` mirrors the provider ids of `@uni/integrations`.
- `app/routers/mcp.py`, `/v1/me/mcp/*`: MCP Hub: servers (add, rename, rotate token, remove), test (health and discovery), tool allow switches, a manual tool run, and the activity log. `app/mcphub/`: `client.py` (official MCP Python SDK over Streamable HTTP, size caps, failures put into words), `netguard.py` (URL checks and the guarded transport that pins checked addresses), `secrets.py` (Fernet encryption of tokens). `scripts/mcp_demo_server.py` is a local server for trying it.
- `app/routers/engine.py`, `/v1/skills` and `/v1/optimize` (works signed out with a lower rate limit; signed in it applies the user's skill preferences and custom instructions, records usage if allowed, and saves history only when asked and sync is on).
- `app/engine/`: the pipeline and providers: `providers.py` (protocol, Anthropic, chain, builder), `openai_compat.py` (NVIDIA and any OpenAI-compatible endpoint), `model_router.py` (per-request model choice, breakers, fallback, metrics; registry in `models.json`, measured scores in `model_scores.json`), `nvidia_models.py` (discovery). `validation.py` (deterministic checks on names, numbers, currencies, units, constraints and language). Three modes: Quick (one interactive model call, validation, one repair call only on failure; 10 s deadline), Deep (advanced model, validation, review by a different model; 30 s deadline) and Auto (Deep for complex prompts). See [docs/engine.md](docs/engine.md).
- Migrations: Alembic in `apps/api/migrations`.

## Dashboard (`apps/dashboard`)

The browser never sees a token. `/api/auth/[action]` exchanges credentials with the API and sets `uni_at` / `uni_rt` as httpOnly, SameSite=Lax cookies. `/api/uni/[...path]` forwards only allowlisted paths, adds the bearer token, refreshes once on 401, and checks Origin on every mutation. `src/proxy.ts` (Next 16's middleware) sends signed-out visitors to `/login`.

## Extension (`apps/extension`)

- **Content script** (`content.js`, IIFE): mounts a closed shadow root so page CSS can't leak in, positions the UNI button next to the detected prompt box, opens a drawer with `OptimizePanel`. Reads the prompt only when the user opens UNI and has allowed it; writes back only on "Use this prompt". It never submits.
- **Background worker** (`background.js`, ESM): holds tokens in `chrome.storage.local`, does every API call, refreshes tokens, redeems pairing codes.
- **Side panel / popup**: Optimize (from the page or typed), local history, settings.
- Messages between parts are checked by sender id.

## Website (`apps/web`)

Static export with no runtime API calls. The before/after example on the page is real output of the local engine, stored in `src/lib/site.ts`; the skill list is read from `skills/` at build time.
