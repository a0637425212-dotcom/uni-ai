# UNI.AI: notes for agents

Read README.md, ARCHITECTURE.md and TASKS.md first. Keep TASKS.md honest: a status changes only after you have checked it, and say how.

## Commands

- JS: `npm test`, `npm run typecheck`, `npm run build` (extension, web, dashboard).
- API (`apps/api`): `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format --check .`, `uv run alembic upgrade head`.
- Develop with `UNI_ENGINE_PROVIDER=nvidia` (free developer API, key in `apps/api/.env`) or `local`. Use Anthropic only when the user asks; keep `UNI_ENGINE_PAID_FALLBACK=false`.
- NVIDIA models: `uv run python -m app.engine.nvidia_models`. Benchmark: `uv run python ../../evaluations/benchmark_providers.py` (`--dry-run` for no network). Report only measured results.
- Dev login for local testing: `tests/fixtures/dev-account.json` (SQLite only).

Run build, typecheck and tests after each milestone.

## Rules

- No paid actions, public deployments, purchases or destructive operations without explicit approval. Payments only in test mode.
- Never fabricate integrations, auth, usage numbers or test results. The engine must label local results as local.
- Provider keys stay in the API's server env. Never in a browser app, never in a `NEXT_PUBLIC_*` var.
- Never ask for ChatGPT/Claude passwords or session cookies. Never auto-submit a prompt. Never change a subscription automatically.
- Brand: black canvas, orange accent (`--uni-accent`), Instrument Serif / Geist / Geist Mono, typographic wordmark only (no logo yet), no purple.
- Respect font, icon and asset licences; credit icons in the website footer.

## Layout

`apps/api` (FastAPI), `apps/dashboard` (Next, :3001), `apps/web` (Next static export), `apps/extension` (MV3, Vite), `packages/*` (tokens, ui, shared, integrations, analytics, mcp-client), `skills/<category>/<id>/SKILL.md`.

Next 16: route guard is `apps/dashboard/src/proxy.ts` (not middleware.ts). Packages with client components need `"use client"` at the top of the file.
