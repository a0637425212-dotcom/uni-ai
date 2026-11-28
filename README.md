# UNI.AI

**Same idea. Better prompt. Better result.**

UNI.AI is a Chrome extension with its own prompt engine. On chatgpt.com and claude.ai it reads the prompt you
were about to send (only when you click it), works out what you are asking for, activates the relevant skills
and writes a clearer, better-specified version. You see the before and after, then apply it to the prompt box or
copy it. It never presses Send for you.

**v0.1.0 Community Preview.** Free, local-first and open for review: the API, the dashboard and your data run on
your own computer. There is no hosted service, no account with us and no Chrome Web Store listing yet.

![The UNI.AI panel on chatgpt.com, with the optimized prompt, the activated skill and the checks that passed](docs/screenshots/extension-chatgpt-panel.png)

<sub>Captured with an NVIDIA developer key (badge "AI engine"). With no key, the same panel shows results from the
local engine, labelled "Local engine".</sub>

## What it does

| | |
|---|---|
| **Quick, Deep, Auto** | Quick: one fast model call checked by rules (usually 4 to 8 s). Deep: a stronger model plus an independent review (up to 30 s). Auto picks per prompt. |
| **25 professional skills** | Core prompt engineering, Data (DAX, Power BI modelling, SQL), Creative (image, video, motion, voice, creative direction), Development, Marketing, Business and Research. [Skill files](skills/) are plain Markdown. |
| **Creative Intelligence** | Image, video and voice requests are written for the tool that will render them (12 target profiles, among them Midjourney, Nano Banana, Kling, Veo, Seedance and ElevenLabs), not turned into code. |
| **Data Intelligence** | DAX and SQL prompts ask for real measures and tables and never invent table or column names. |
| **Model adapters and router** | NVIDIA's OpenAI-compatible catalogue with a per-request model router and circuit breakers, Anthropic Claude, and a local rule-based engine. |
| **Validation engine** | Every result is checked (intent kept, deliverable kept, no invented facts, format) and the checks are shown. |
| **Local fallback** | When no provider is configured, or it fails or runs out of time, the local engine answers, and the result is labelled as local. It is never presented as an AI result. |
| **Dashboard** | Overview, Prompt Studio, History, Skills, MCP Hub, Devices, Subscriptions tracker, Settings with JSON export and account deletion. |
| **MCP Hub** | Connect remote MCP servers (Streamable HTTP), list their tools and call allowed ones from the dashboard. Tokens are encrypted at rest. |

## Install (Windows)

You need **Node.js 20.19+** and **[uv](https://docs.astral.sh/uv/)** (uv installs the right Python by itself), Chrome, an internet
connection for the first setup, and about 3 GB of disk.

1. Download `uni-ai-0.1.0-community-preview.zip` from [Releases](../../releases) and extract it.
2. Double-click **`setup.bat`**. It checks the prerequisites, installs everything into the folder, creates the local
   database and secrets, and builds the dashboard and the extension.
3. Double-click **`start.bat`**. The API and the dashboard start in the background and the dashboard opens at
   `http://localhost:3001`. Create your local account.
4. In Chrome, open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and choose the
   **`extension`** folder inside UNI.AI.
5. Open chatgpt.com or claude.ai, write a prompt and click **UNI**. To sync history with the dashboard, create a
   pairing code in **Devices** and enter it in the extension's side panel.

`stop.bat` stops UNI.AI. `configure-ai.bat` switches the engine. `reset-password.bat` resets a local password.
`status.bat` shows what is running. Step by step, with screenshots: **[docs/install.md](docs/install.md)**. When
something goes wrong: **[docs/troubleshooting.md](docs/troubleshooting.md)**.

## AI engine: local first, your own key if you want

| Engine | Key | What it costs | Where your prompt goes |
|---|---|---|---|
| **Local engine** (default) | none | nothing | nowhere: it runs inside the API on your computer |
| **NVIDIA API catalogue** | your own, from build.nvidia.com | free developer access, with limits NVIDIA sets, under NVIDIA's API Trial Terms (development and evaluation) | from your computer to NVIDIA |
| **Anthropic Claude** | your own, from console.anthropic.com | billed to your Anthropic account | from your computer to Anthropic |

Run `configure-ai.bat` to choose. Keys are stored in **Windows Credential Manager** (entries named `uni-ai`), read
only by the local API, never by the extension, the dashboard pages or a website. UNI.AI ships no key, and paid
providers are never used as a fallback (`UNI_ENGINE_PAID_FALLBACK=false`).

## Screenshots

| | |
|---|---|
| ![Apply puts the optimized prompt in the ChatGPT prompt box and marks the button Applied; nothing is sent](docs/screenshots/extension-chatgpt-applied.png) | ![Dashboard overview: optimizations per day, by platform and most used skills](docs/screenshots/dashboard-overview-1440.png) |
| Apply fills the prompt box. Nothing is sent. | The dashboard, on your computer. |
| ![Extension side panel, paired with the local account](docs/screenshots/extension-sidepanel-paired.png) | ![Website hero](docs/screenshots/website-hero-1440x900.png) |
| Side panel: Optimize, History, Settings. | The project website. |

## Architecture

```mermaid
flowchart LR
  subgraph Chrome
    CS["Content script<br/>UNI button + panel<br/>(chatgpt.com, claude.ai)"]
    SP["Side panel and popup"]
    BG["Background worker<br/>holds the extension session"]
    CS --> BG
    SP --> BG
  end
  subgraph Your computer ["Your computer (127.0.0.1 only)"]
    DB[(SQLite<br/>apps/api/uni.db)]
    API["UNI API (FastAPI, :8000)<br/>engine, skills, validation,<br/>auth, history, MCP Hub"]
    DASH["Dashboard (Next.js, :3001)<br/>server-side proxy,<br/>httpOnly cookies"]
    CM["Windows Credential Manager<br/>secrets and your own keys"]
    API --- DB
    API -.reads.- CM
    DASH -->|Bearer token| API
  end
  BG -->|Bearer token| API
  API -->|"only with your key"| PROV["NVIDIA API catalogue<br/>or Anthropic"]
  API --> LOCAL["Local engine<br/>(no network)"]
```

The engine pipeline (intent, skill routing, compilation, validation, optional review and refinement, local
fallback) is described in [docs/engine.md](docs/engine.md); the parts and their contracts in
[ARCHITECTURE.md](ARCHITECTURE.md); the security model in [SECURITY.md](SECURITY.md).

## Technology

| Part | Stack |
|---|---|
| Extension | Chrome Manifest V3, React 19, TypeScript, Vite, Tailwind CSS 4, closed shadow DOM in the page |
| API | Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2 (async) + Alembic, SQLite locally (PostgreSQL supported), Argon2id, JWT with rotating refresh tokens, `keyring` |
| Engine | OpenAI-compatible client (NVIDIA), Anthropic SDK, model router with measured quality and latency, rule-based local engine, 25 Markdown skills, MCP client |
| Dashboard | Next.js 16 (App Router), React 19, TanStack Query, Recharts, backend-for-frontend proxy |
| Website | Next.js static export, three.js hero scene, no cookies or analytics |
| Quality | Vitest (41 tests), pytest (765 tests), Ruff, strict TypeScript, measured benchmarks in `evaluations/` |

## Privacy and security in one paragraph

UNI.AI reads the prompt box only when you click it, never your conversation, never asks for your ChatGPT or Claude
password or cookies, and never sends a message for you. Everything it stores is on your computer: Chrome storage
for the extension, a SQLite file for the dashboard. With the default local engine nothing leaves your computer;
with your own key, the prompts you optimize go to that provider. Details: [PRIVACY.md](PRIVACY.md).

## Known limitations

Windows scripts only (the code runs on macOS and Linux, but there is no installer for them yet); the extension is
loaded in developer mode; only ChatGPT and claude.ai have the in-page button, checked on chatgpt.com signed out;
no email (password reset runs on your computer). The full list: [docs/known-limitations.md](docs/known-limitations.md).

## For developers

```powershell
npm install
```

```powershell
cd apps/api; uv sync; uv run alembic upgrade head; cd ../..
```

`npm run dev:api`, `npm run dev:dashboard`, `npm run dev:web` and `npm run dev:extension` run each part with
reload. Checks: `npm test`, `npm run typecheck`, `npm run build`, `npm run test:api`, and in `apps/api`
`uv run ruff check .`. Engine benchmarks and the A/B harness: [docs/engine.md](docs/engine.md).

## Documentation

- [docs/install.md](docs/install.md): installation guide
- [docs/troubleshooting.md](docs/troubleshooting.md): when something goes wrong
- [PRIVACY.md](PRIVACY.md): what is read, stored and sent
- [docs/known-limitations.md](docs/known-limitations.md)
- [ARCHITECTURE.md](ARCHITECTURE.md), [docs/engine.md](docs/engine.md), [SECURITY.md](SECURITY.md), [DESIGN_SYSTEM.md](DESIGN_SYSTEM.md)
- [CHANGELOG.md](CHANGELOG.md), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- [TASKS.md](TASKS.md): the status of every item, and how it was checked

## Licence

Not chosen yet: see [docs/license-proposal.md](docs/license-proposal.md). Until a licence is added, the code is
published for reading and evaluation only.

ChatGPT, Claude and the other names shown are trademarks of their owners. UNI.AI is independent and not affiliated
with or endorsed by them.
