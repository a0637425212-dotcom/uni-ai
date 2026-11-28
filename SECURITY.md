# Security

Report a vulnerability privately to the maintainers (GitHub's "Report a vulnerability" on the repository's
Security tab, once it is public); don't open a public issue.

## The local Community Preview (`UNI_ENV=local`)

- Every service listens on `127.0.0.1`. `app/serve.py` refuses any non-loopback address unless `UNI_ENV=production`
  (tested), because a local install accepts any unpacked extension's origin, sends no email and is meant for one
  person on one computer. The production guards below are unchanged.
- `setup.bat` generates a fresh sign-in secret and MCP token key per install and stores them, with any provider key
  the user adds through `configure-ai.bat` (hidden prompt, never a command-line argument), in the OS credential
  store (Windows Credential Manager, service `uni-ai`) through `keyring`. `apps/api/.env` then holds no secret. A
  value in the environment or `.env` wins; development, test and production never read the credential store.
- No key ships with UNI.AI. Paid providers stay off as a fallback.
- Password reset without email runs on the computer (`reset-password.bat`): it needs access to the install
  folder, revokes every device and is refused outside `local` and `development`.
- Before publishing, `scripts/release/scan_secrets.py --history` scans the files and the Git history for keys,
  tokens, private keys, `.env` files, databases and personal data; `build_release.py` refuses to package when it
  finds anything blocking.

## Secrets

- AI provider keys (`NVIDIA_API_KEY`, `ANTHROPIC_API_KEY`) live only in the API's server environment or `apps/api/.env`, held as secret values and never logged or returned by `/health`. A test checks that the key appears in neither health output, API responses nor logs.
- NVIDIA's hosted API is used under its API Trial Terms of Service, for development and evaluation. The API refuses it in production unless `UNI_NVIDIA_HOSTED_IN_PRODUCTION=true` is set deliberately.
- Paid providers are never called as a fallback unless `UNI_ENGINE_PAID_FALLBACK=true`.
- The model router only routes between free NVIDIA models; `/health/engine` returns model ids, breaker states and latency/quality numbers, never keys or prompt text (tested). Its metrics file (`apps/api/.cache/router_metrics.json`, git-ignored) holds numbers only.
- No browser client (website, dashboard, extension) ever receives a provider key, and nothing in `apps/web`, `apps/dashboard/src` (client code) or `apps/extension` references it.
- `UNI_JWT_SECRET` must be a random 32+ character value in production; the API refuses to start in production with the dev default or with SQLite.
- `.env` files are git-ignored; only `.env.example` files are committed.

## Authentication

- Passwords: Argon2 hashes; at least 10 characters mixing letters with numbers or symbols.
- Access tokens: short-lived JWTs (15 min). Refresh tokens: opaque, stored hashed, rotated on every use and bound to a device row; a rotated token stops working immediately. Every access token is checked against its device, so a revoked device is rejected even before its access token expires. Reuse of the token a device last rotated away is treated as theft: the device is revoked and `auth.refresh_reuse` is written to the audit log. A repeat within 10 seconds (two tabs refreshing at once) is refused without revoking. Only the most recent replaced token is remembered, so an older copy is simply refused.
- Email verification and password reset use single-use, hashed, expiring tokens. Reset signs out every device.
- Extension pairing: a one-time code made in the signed-in dashboard (10 min, works once), redeemed by the extension's background worker. The extension never sees the account password. UNI never asks for ChatGPT or Claude passwords or session cookies.
- Revoking a device in the dashboard signs it out at its next request.
- Rate limits on login, signup, reset, pairing and optimize (in-process; needs Redis when running more than one instance).

## Dashboard

- Tokens are kept in httpOnly, SameSite=Lax cookies set by the Next server; client JavaScript can't read them.
- The `/api/uni/*` proxy forwards only an allowlist of API paths, caps bodies at 256 KB, and rejects mutations whose Origin/Referer isn't the dashboard.
- Security headers: `X-Frame-Options: DENY`, `nosniff`, strict referrer policy, permissions policy.

## Extension

- Permissions: `storage`, `sidePanel`; host access only to chatgpt.com, claude.ai and the UNI API.
- The UI runs in a closed shadow root; page scripts can't read it.
- It reads the prompt box only after the user opens UNI and has allowed it, writes back only on "Use this prompt", and **never submits a prompt**.
- Runtime messages are accepted only from the extension's own id. Strict extension-page CSP (`script-src 'self'`).

## MCP Hub

- Remote Streamable HTTP servers only, reached by the API, never by a browser. Addresses must be https on a standard port, with no user name or password in them. Private, loopback, link-local (cloud metadata), carrier-NAT, multicast and reserved addresses are refused, including IPv4-mapped and 6to4 forms and names like `localhost`, `.local`, `.internal`.
- Every connection the SDK opens goes through `GuardedTransport`: it resolves the name itself, refuses if any answer is non-public, connects to the address it checked, and keeps TLS verification on the real host name (SNI). DNS rebinding can't reach an internal address. Redirects aren't followed.
- `UNI_MCP_ALLOW_PRIVATE_NETWORKS=true` lifts this for a local test server in development; the API refuses to start with it in production.
- Bearer tokens are encrypted with Fernet (`UNI_CREDENTIAL_KEY`), never returned, logged or exported. Removing a server deletes its token, tool choices and log; the token should also be revoked on the server's side.
- Every tool starts off. If a tool's name, description, schema or hints change, it's turned off until the user allows it again. A tool runs only when the user clicks Run, once; nothing runs on its own, and the engine doesn't use MCP tools.
- What a server sends (descriptions, hints, output) is untrusted: size-capped and shown as plain text. Hints like read-only are labelled as the server's claim.
- Time limits on connecting (15 s) and on each call (30 s), a 16 KB cap on arguments, 20 servers per user, a per-user rate limit. The log keeps what ran, when, the outcome and the duration, not arguments or output. Each user sees only their own servers.

## Data

- History is saved to the account only when sync is on and the user ticks "Save to history". Turning sync off deletes synced history.
- Activity counts store platform, mode, skills and score, never prompt text, and can be turned off.
- Users can export everything as JSON and delete their account (password confirmed), which removes all their rows and devices.
- In development, emails are printed to the API console instead of being sent. Production refuses to send mail until a provider is configured.

## Guardrails for contributors and agents

No paid actions, public deployments, purchases or destructive operations without explicit approval. Use test mode for anything payment-related. Never fabricate integrations, auth, usage numbers or test results. Never automatically submit a prompt or change a subscription.
