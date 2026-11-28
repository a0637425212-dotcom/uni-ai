# Production readiness (V1, desktop)

> **Superseded for v0.1.0 (27 November 2026).** The release strategy changed to a local-first Community Preview
> with no hosted service: see [install.md](install.md) and [release-checklist.md](release-checklist.md). Blockers
> 1 to 4 below apply only to a future hosted version; blocker 5 (signed-in ChatGPT and claude.ai) still applies.
> The review stays as the starting point if a hosted version is ever planned.

Review of 2026-11-27. Nothing has been deployed, bought or published. Each line says what was checked in the code
or in a run; "decision" marks what needs the owner's choice or approval before launch.

## Launch blockers

| # | Blocker | Why | What unblocks it |
|---|---|---|---|
| 1 | **No production AI provider** | The engine runs on NVIDIA's hosted API catalog, which is for development and evaluation under NVIDIA's API Trial Terms; the API refuses it in production (`config.py` guard). Anthropic is wired but no call has ever reached it (no key on this machine). | Decision: a paid provider (Anthropic key + approval), a licensed or self-hosted NIM (`UNI_NVIDIA_BASE_URL`), or launch with the labelled local engine only. Then update the privacy page's provider sentence. |
| 2 | **No hosting, database or domain set up** | API needs Postgres (SQLite is refused in production), a host with HTTPS, and DNS for `uni-ai.site`, `app.` and `api.` (names used in code; ownership not checked). | Decision + approval: choose hosts (static web, Node dashboard, Python API, Postgres e.g. Neon) and deploy. |
| 3 | **No email provider** | Verification and password-reset mail can't be sent; production refuses to send until one is configured. | Decision: provider and account. |
| 4 | **Chrome Web Store listing** | Needs a developer account (one-time fee: a purchase, needs approval), a 128 px icon (the manifest has no `icons`; the brand has no logo yet, only the wordmark), store screenshots (1280×800), the privacy-practices form and a permission justification. | Decision on the icon (a typographic mark is consistent with the brand rules), then the owner submits. |
| 5 | **Signed-in ChatGPT and claude.ai not checked** | The extension was checked on chatgpt.com signed out only; claude.ai shows automated browsers a Cloudflare check. | A person runs `docs/extension-testing.md` in their own signed-in Chrome. |

## Area by area

### Security and authentication (ready, with config)
- Passwords Argon2id; 15 min JWT access tokens; rotating, hashed refresh tokens bound to a device; reuse detection; pairing codes single-use, 10 min (`SECURITY.md`, pytest).
- Production guards in `apps/api/app/config.py`: refuses the dev JWT secret or one under 32 chars, SQLite, private-network MCP and the NVIDIA trial API.
- API headers: `nosniff`, `X-Frame-Options: DENY`, `no-referrer`, `no-store`, HSTS in production. `/docs` and `/openapi.json` are off in production.
- Dashboard: tokens only in httpOnly, `secure` (production), `SameSite=Lax` cookies through the BFF; same-origin check on mutations; security headers in `next.config.ts`. No Content-Security-Policy yet (worth adding at hosting time).
- Rate limits are in-process: fine for one API instance; move to Redis before running more than one.

### Environment variables
- API: `apps/api/.env.example` lists every setting. Production must set `UNI_ENV=production`, `UNI_DATABASE_URL` (postgresql+asyncpg), `UNI_JWT_SECRET`, `UNI_APP_URL`, `UNI_CORS_ORIGINS`, `UNI_EXTENSION_ORIGINS` (the store extension id), `UNI_CREDENTIAL_KEY`, the chosen provider's key, and keep `UNI_ENGINE_PAID_FALLBACK=false` unless approved.
- Dashboard: `UNI_API_URL`, `UNI_APP_URL` (server only, never `NEXT_PUBLIC_*`).
- Website: `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_APP_URL` at build time. **Without `NEXT_PUBLIC_APP_URL` the public "Sign in" link points to `localhost:3001`.**
- Extension: build for the store with `VITE_UNI_API_TARGET=production` (API `https://api.uni-ai.site`). Since 2026-11-27 that build also drops the `localhost` host permission from the manifest.
- No provider key is referenced in any browser app (`SECURITY.md`, checked by grep in an earlier review).

### HTTPS and CORS
- API CORS: explicit origins only, `allow_credentials=false` (bearer tokens, no cookies). In development any `chrome-extension://` origin is allowed; in production only the ids in `UNI_EXTENSION_ORIGINS`.
- HTTPS is the host's job; HSTS is sent by the API in production. The dashboard sets `secure` cookies in production.

### Hosting
- Website: static export (`apps/web/out`). The host should serve gzip or brotli, `Cache-Control: public, max-age=31536000, immutable` for `/_next/static/*`, revalidation for HTML, and `/opengraph-image` (no extension) as `image/png`. `apps/web/scripts/serve_prod.py` does exactly this locally and is what the desktop Lighthouse numbers were measured on.
- Dashboard: `next start` (Node). API: uvicorn behind the host's TLS; run `uv run alembic upgrade head` on deploy (4 migrations).

### Database persistence
- SQLAlchemy async with Alembic migrations; Postgres required in production. Backups and point-in-time recovery depend on the chosen host (decision). Account deletion removes all of a user's rows (tested).

### Privacy policy
- `/privacy` describes what the extension reads (only the prompt box, on click), what the API stores and how to export or delete. Updated 2026-11-27: it named Anthropic as the processor, which was not true of any run; it now says the configured provider, NVIDIA's hosted API in the developer preview, and that the local engine sends nothing to a provider. **Must be updated again when the production provider is chosen.**
- No cookies or analytics on the website.

### Chrome Web Store requirements (status)
- Manifest V3, minimal permissions (`storage`, `sidePanel`), host access only to chatgpt.com, claude.ai and the UNI API. No remote code (CSP `script-src 'self'`). Single purpose: optimize the prompt in the box before you send it.
- Missing: icons (16/32/48/128), store screenshots and promo tile, privacy-practices answers (prompt text is "user-generated content" sent to the developer's server), a public privacy policy URL (needs the website deployed).
- The store build must not include source maps unless wanted (the build currently emits them).
