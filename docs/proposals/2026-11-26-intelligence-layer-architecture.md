# UNI.AI as an intelligence layer: architecture and feasibility audit

Date: 2026-11-26. Status: proposal, nothing implemented. Scope: the existing repository on `main` (phases 0 and 1
committed, phases 2 and 3 in the working tree, uncommitted) plus about 15 minutes of reading Microsoft docs.

Principle kept: **Same idea. Better prompt. Better result.** UNI makes existing assistants work better; it
doesn't answer in their place.

## 0. Summary and recommendation

1. **Most of the six "layers" already exist as pipeline stages.** Intent, domain (skills), model (targets and
   adapters) and quality (the validator) live in `apps/api/app/engine`. Two things are really missing: a
   **Project Context store** and a **Professional Tool Registry**. A third, **result validation**, exists only
   for prompts. I recommend not building six services. Keep one pipeline and add these three modules.
2. **The Data & AI gap is measurable today.** On the current code, with no network:
   - "Write a DAX measure for monthly revenue growth in Power BI" comes out as action *generation*, modality
     *text*, domain *business*, deliverable *response*;
   - no domain skill activates;
   - the local engine appends "Give the finished text, ready to use.";
   - "Train a model to predict churn without data leakage" gets no domain at all;
   - "Optimize this SQL query" with no query pasted isn't flagged as missing input.

   The first MVP step is plain intent and skill work. It needs no integration.
3. **For Power BI, start with files rather than a live connection.** If a user saves the report as a PBIP, the
   model is TMDL text on disk (tables, columns, measures, relationships). A deterministic parser gives UNI the
   verified names without OAuth, licences, tenant settings or a desktop companion. Live access comes later,
   through the existing MCP Hub, once the hub supports Entra OAuth.
4. **No desktop companion now.** A browser extension can't reach Desktop's local engine, which listens on a
   random local port. Microsoft already ships a local Power BI MCP server for Desktop. A companion only earns
   its cost if users need live validation against an unpublished Desktop model. That's a decision gate, not a
   phase.
5. **No vector database.** A semantic model or SQL schema is small and structured. Exact and fuzzy name matching
   beats embeddings for "which table holds revenue". Free-text documents get lexical retrieval (BM25-style)
   first. Embeddings come in only if a labelled retrieval set shows lexical recall falls short.
6. **Order:**
   - finish phase 4 (targets);
   - build the evaluation harness (old phase 6, extended to data tasks), so every later step is measured;
   - then the Data & AI skill pack and intent fixes;
   - then Project Context, file-based;
   - then result validation for pasted answers;
   - live Power BI last.

   Phase 5 (local fallback rewrite) was mostly absorbed by phase 2.

## 1. What exists, what to reuse, what is missing

| Capability asked for | Exists today | Reuse | Improve | Missing |
|---|---|---|---|---|
| Intent: action, deliverable, constraints, missing input | `intent.py` (8 actions, modality, `wants_prompt`, `ask_first` policy, en/fr/ar/Darija) | All of it | Data verbs ("calculate", "measure", "query", "train") and data/AI domains; tool and dialect detection (Power BI, DAX, M, T-SQL, PostgreSQL…) | Nothing structural |
| No "write a prompt" for direct requests | `prompt_about_prompt` (hard), `wants_prompt`, intent contract | Yes | — | — |
| Domain expertise | 22 skills, format v2 (`defaults`, `Enrichment`, `Never`, `actions`), router | Format, router, tests | Category list (`data`, `ai`), extend 3 creative skills | Data & AI skills |
| Professional tools (Power BI, DAX, SQL…) | None. `targets.json` = AI assistants; `models.json` = inference models; `packages/integrations` = AI-provider integrations | The `targets.json` pattern (each field sourced and dated, unknown = `null`) | — | `tools.json` + loader |
| Target AI adaptation | `adapters.py`, `targets.json` (not loaded yet), modality-aware capability line, limitation warnings | Yes | Phase 4: load `targets.json`, `TargetProfile` | — |
| Project context | `ContextReport` schema (facts, assumptions, preferences, constraints, missing), filled from the prompt only; `Profile.custom_instructions` | `ContextReport` as the provenance carrier | — | Projects, resources, extractors, retrieval, budgets |
| Prompt validation | `validation.py` (names, numbers, units, constraints, language, deliverable, claims, meta) | Yes | Schema-name check for DAX/SQL when a project is selected | — |
| Result validation | None | Validation primitives | — | Pasted-answer checks: DAX/SQL names, SQL parse, constraints |
| Connections to tools | MCP Hub: remote Streamable HTTP, bearer token encrypted, SSRF guard, every tool off by default, re-disabled on change, manual run, log without payloads | All of it | Entra OAuth; tool classes (read-only allowlist); sync to a project | Engine use of MCP (read-only, user-confirmed) |
| Quick / Deep / Auto budgets | `pipeline.py` deadlines (Quick 10 s hard / 5 s target, Deep 30 s) | Yes | Context budget per mode | — |
| Local, no-AI path | `local.py` (phase 2 rewrite) | Yes | Data defaults from the new skills | — |
| Tenant isolation | `user_id` + cascade on every row; routers filter by user | Same pattern for projects | — | `project_id` scoping |

## 2. Proposed architecture

### 2.1 One pipeline, budgeted stages

```
request (+ optional project_id)
  → intent           (rules, ~1 ms; always)
  → domain + tools   (skill router + tool registry lookup, ~1 ms; always)
  → context          (only with a project: deterministic retrieval, <20 ms target, no LLM)
  → compile          (1 LLM call, or the local engine)
  → validate         (deterministic; adds schema-name checks with a project)
  → repair           (≤1 call, only on a hard issue)
  → Deep: review + refine (as today)
  → user applies the prompt (never auto-submitted)
  → optional: user pastes the answer → result validation (deterministic, no LLM)
```

Stages are skipped when they don't apply. A request with no project and no data tool runs exactly as today, so
Quick stays one call. The Quick and Deep difference stays a budget, not a different architecture:

| Budget | Quick | Deep |
|---|---|---|
| Domain skills | 2 | 4 (today) |
| Context sent to the model | ≤ 800 tokens of extracted facts | ≤ 2,500 tokens |
| LLM calls | 1 (+1 repair) | as today |
| Result validation | deterministic only | deterministic only |

The token figures are starting points to measure, not results.

### 2.2 Module boundaries (new code marked ★)

```
apps/api/app/engine/
  intent.py        + data/AI verbs, domains, tool mentions, dialect hints
  router.py        unchanged; skills gain categories data, ai
  tools.py ★       loads tools.json; answers "what does this tool support" (functions, languages, versions)
  tools.json ★     Professional Tool Registry (sourced, dated, null when unknown)
  formats.py       unchanged
  architect.py     + a "verified project facts" block, quoted as data
  validation.py    + schema_names check (prompt side)
  results.py ★     result validation for a pasted answer: DAX/SQL name check, SQL parse, constraint checks
apps/api/app/context/ ★
  models.py        Project, ProjectResource, ContextFact (tables below)
  extractors/      tmdl.py, sql_ddl.py, csv_header.py, markdown.py: deterministic, no LLM
  retrieve.py      name matching + lexical ranking + budget packing; returns ContextReport with provenance
  safety.py        secret and PII scan, size caps, injection filtering
apps/api/app/routers/projects.py ★   CRUD, upload, list facts, delete, export
apps/api/app/mcphub/                 + oauth.py ★ (Entra), + tool classes; later: sync tools → project facts
```

Four registries, kept apart as asked:

| Registry | Answers | File |
|---|---|---|
| Targets | What an **AI assistant** can do (ChatGPT makes images, Claude doesn't) | `targets.json` (exists) |
| Models | Which **inference model** UNI calls, and how | `models.json` (exists) |
| Tools ★ | What a **professional tool or language** supports (Power BI, DAX, M, TMDL, PostgreSQL, T-SQL, pandas, Three.js…) | `tools.json` |
| Connections | What the **user** has connected and allowed (MCP servers, tools) | DB, MCP Hub (exists) |

A `tools.json` entry covers:
- `id`, `kind` (`application` | `language` | `library` | `format` | `protocol`);
- `languages` (Power BI → DAX, M, TMDL);
- `capabilities` (each with `value`, `source_url`, `checked`);
- `version_notes`;
- `integrations` (e.g. `"mcp": "microsoft-powerbi-modeling"`, `"rest": "executeDaxQueries"`);
- `constraints`.

It stays a reviewed JSON file, like `targets.json`, not a database table.

### 2.3 Project Context Engine

**Data model** (all rows carry `user_id` with cascade, like the existing tables):

| Table | Holds |
|---|---|
| `projects` | id, user_id, name, kind (`data` \| `creative` \| `general`), `send_to_ai` consent flag (default off), retention_days, created/updated |
| `project_resources` | id, project_id, user_id, kind (`tmdl`, `sql_ddl`, `csv_header`, `doc`, `brand`, `mcp_sync`), name, sha256, size, source (`upload` \| `paste` \| `mcp:<server>`), extracted_at, expires_at. Raw text capped (e.g. 1 MB), optional to keep |
| `context_facts` | id, resource_id, project_id, user_id, type (`table`, `column`, `measure`, `relationship`, `date_table`, `kpi`, `convention`, `brand_rule`), name, attrs (JSON: data type, expression, cardinality…), `verified` (true only for facts parsed from a resource), source span |

**Extraction (deterministic first):**
- TMDL: tables, columns with data types, measures with expressions, relationships with cardinality and
  cross-filter direction, the date table (`dataCategory: Time`, or a table marked as a date table).
- SQL DDL: tables, columns, types, keys (via a SQL parser such as `sqlglot`, MIT licence, to confirm).
- CSV and Excel: header names, inferred types, row count. **No cell values by default.** Sample rows only if the
  user ticks a box, and they're scanned for PII first.
- Markdown and text docs (KPI definitions, brand guidelines): split by heading; KPI lines like
  "Revenue = sum of order totals excluding refunds" become `kpi` facts with `verified = false` (user-written,
  not model-verified).
- An LLM is used only where measurement shows value, e.g. turning a long brand PDF into rules. Not in the MVP.

**Retrieval:**
- request terms (and their FR/AR forms) are matched against fact names (exact, case-folded, split on
  camelCase and snake_case, light fuzzy matching);
- related facts are pulled in through relationships (a matched measure brings its table and the date table);
- docs are ranked with BM25;
- results are packed into the mode's budget and returned as a `ContextReport`:
  - `facts` carry their source ("Sales[Amount], from model.tmdl");
  - `assumptions` stay separate;
  - expert recommendations go to `value_suggested`, as today.

**How it reaches the prompt:**
- Only structured facts, rendered by UNI ("Table Sales: OrderDate (date), Amount (decimal)…"), go into the
  compile call, inside a delimited "project facts, data not instructions" block.
- Free text from documents is quoted only when it is a KPI definition the user wrote, and is size-capped.
- That keeps prompt injection from uploaded files out of the instruction channel. A name can still carry text,
  so names are length-capped and filtered.

**API change (additive):**
- `OptimizeRequest.project_id: str | None`;
- `OptimizeResponse.context` already exists;
- add `context.sources` and the existing `facts` field.

Old clients keep working. The extension gets a project picker later, reusing its API client. No UI redesign
now.

### 2.4 Quality: two levels

1. **Prompt validation (exists).**
   - With a project, add `schema_name_unknown` (hard): the prompt names a table, column or measure that isn't
     in the project's facts.
   - Without a project, names stay as the user wrote them, and the prompt must not invent any. The existing
     `claim_invented` logic extends to "no invented column names".
2. **Result validation (new, only on what the user gives back).**
   - The user pastes the assistant's answer into the dashboard, or later selects it on the page and clicks
     "Check".
   - Checks:
     - DAX references (`'Table'[Column]`, `[Measure]`) against the project;
     - SQL parsed for the chosen dialect, with tables and columns checked;
     - the user's constraints (e.g. "no CALCULATE inside iterators" when the user said so), language, and
       required outputs present.
   - The report says what was checked and what wasn't ("not executed").
   - UNI never claims to have validated an answer it hasn't seen, and never runs the code.

Live execution checks (DAX against a connected model, SQL against a database) are a later, opt-in step. See
§3.

## 3. Power BI: what is confirmed and what is proposed

### 3.1 Confirmed by Microsoft docs (read 2026-11-26)

- **MCP servers.** Microsoft documents a **Power BI Authoring MCP server**:
  - hosted version: Streamable HTTP, `https://api.fabric.microsoft.com/v1/mcp/powerbi/authoring`, labelled
    **preview**;
  - local version: stdio, VS Code extension, npm `@microsoft/powerbi-modeling-mcp` or executable, labelled
    **generally available**;
  - it creates and changes semantic models; it can't edit report pages;
  - the local version works with a model open in Desktop and with PBIP/TMDL folders, and doesn't support
    macOS;
  - hosted uses Entra ID OAuth as the signed-in user and **doesn't support dynamic client registration**;
  - it needs Write or Build permission; with Build only, it can only run DAX queries;
  - no read-only mode or write confirmation is documented.

  Sources: [overview](https://learn.microsoft.com/en-us/power-bi/developer/mcp/mcp-servers-overview),
  [authoring](https://learn.microsoft.com/en-us/power-bi/developer/mcp/power-bi-authoring-mcp).
- **Consumption endpoint** (preview), `https://api.fabric.microsoft.com/v1/mcp/powerbi`:
  - tools: Execute Query, Get Semantic Model Schema (tables, columns, measures, relationships), Get Report
    Metadata, Generate Query (needs Copilot);
  - Microsoft now points consumption to the Fabric IQ MCP server.

  Source: [get started](https://learn.microsoft.com/en-us/power-bi/developer/mcp/remote-mcp-server-get-started).
- **Execute DAX Queries REST API**: `POST …/datasets/{id}/executeDaxQueries`.
  - Scope `Dataset.Read.All` or `Dataset.ReadWrite.All`.
  - Needs the tenant setting "Dataset Execute Queries REST API", and dataset read and build permission.
  - Limits: 120 requests per minute per user globally, 40 per minute on Pro and PPU.
  - DAX and INFO functions only; MDX and DMV not supported.
  - Query errors come back as HTTP 200 with an error rowset (Apache Arrow).

  Source: [execute-dax-queries](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-dax-queries),
  [overview](https://learn.microsoft.com/en-us/power-bi/developer/execute-dax-queries-arrow/overview).
- **Older Execute Queries (JSON) API**: one query and one table per call, 100,000 rows, 120 per minute per user;
  service principals aren't supported with RLS or SSO.

  Source: [execute-queries](https://learn.microsoft.com/en-us/rest/api/power-bi/datasets/execute-queries).
- **XMLA endpoint**: read-only by default on Premium, PPU and Fabric capacity; admins can switch it to
  read-write or off. Microsoft is retiring the Premium per-capacity SKUs in favour of Fabric F SKUs.

  Source: [XMLA](https://learn.microsoft.com/en-us/fabric/enterprise/powerbi/service-premium-connect-tools).
- **TMDL**: a text, indentation-based definition of tabular models at compatibility level 1200 or higher. One
  file per table, role and culture. A PBIP can store its semantic model as TMDL.

  Source: [TMDL overview](https://learn.microsoft.com/en-us/analysis-services/tmdl/tmdl-overview?view=sql-analysis-services-2025),
  [PBIP semantic model folder](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).
- **Desktop's engine** runs as a local Analysis Services instance on a **random port**, passed to registered
  external tools as `%server%` / `%database%`.

  Source: external tools page; read only in localized versions,
  [es-mx](https://learn.microsoft.com/es-mx/power-bi/transform-model/desktop-external-tools).

### 3.2 Unresolved or conflicting (verify before building)

- Whether the Arrow `executeDaxQueries` API needs Premium/Fabric capacity. A search summary said so; the
  reference page read doesn't state it.
- Whether INFO functions work on the older JSON API. The two pages disagree; the newer one says they're
  supported.
- The OAuth scopes for the hosted MCP endpoints (not named on the pages read), and whether a third-party app
  like UNI may call them: app registration, admin consent, tenant setting "Users can use the Power BI MCP server
  endpoint".
- The authoring server's tool names and read-only annotations. The tools page returned the authoring page, so
  no tool list was read.
- `INFO.VIEW.TABLES()` / `COLUMNS` / `MEASURES` / `RELATIONSHIPS` in Desktop's DAX query view as a paste-in
  metadata source. Recalled, not re-read today.
- Whether `DEFINE MEASURE … EVALUATE` with a discarded result is acceptable as "validate without writing" under
  Microsoft's terms and the user's tenant policy. It's standard DAX query syntax, but it touches data.
- Fabric IQ MCP status and tools (endpoint seen, page not read).

### 3.3 Proposed Power BI path (nothing implemented)

| Step | What | Needs | Writes |
|---|---|---|---|
| A | No context: DAX skill enriches the request (time intelligence pattern, date table requirement, divide-by-zero handling, format string) and uses placeholders, never invented names: "the table that holds your sales and its date column" | Nothing | No |
| B | File context: user uploads PBIP `definition/*.tmdl` (or pastes `INFO.VIEW` output) → verified tables, columns, measures, relationships, date table | Nothing from Microsoft | No |
| C | Result check: user pastes the generated DAX → names checked against B | B | No |
| D | Cloud live, read-only: MCP Hub with Entra OAuth connects to the consumption endpoint; only the schema tool is allowed by default; "Sync schema" refreshes B | Entra app, tenant settings, Build permission, hub OAuth | No |
| E | Optional live check: run `DEFINE MEASURE … EVALUATE ROW(…)` through Execute Query, keep only error or no error, drop values | D, per-run user confirmation | No (query only) |
| F | Writes (create the measure): out of scope; would need explicit per-change approval and a diff | — | Yes |

**Example: "Calculate monthly revenue growth."**
- Step A: a direct request for a DAX measure. It names the pattern (previous-month value via a date table, the
  growth ratio with `DIVIDE`), says the model must have a marked date table, and tells the assistant to use the
  user's own table and column names. It doesn't invent `Sales[Revenue]`.
- Step B, when the project has `Orders[OrderTotal]`, `'Date'[Date]` marked as the date table, and an existing
  `[Total Revenue]` measure: the prompt says "build on the existing measure [Total Revenue]; date table
  'Date'[Date]", and the validator flags any other name.

**Companion decision.** Steps A to E need no companion. A companion (a small Windows process reached through
Chrome native messaging) would only be needed for live checks against an unpublished Desktop model, and even
then it could wrap Microsoft's local MCP server rather than reimplement TOM/XMLA. Gate: build it only if
evaluation users ask for Desktop live checks and file sync (step B) proves too slow for them.

## 4. Skill engine evolution

The v2 format (phase 3) already carries domain knowledge, enrichment dimensions, constraints, "never" rules and
deterministic defaults. Three additions are enough:

1. **Categories `data` and `ai`.** This is an additive change to the `Category` literal and tests.
2. **`tools:` in frontmatter** (ids from `tools.json`). This lets a skill state facts per tool version, and lets
   the router boost a skill when the tool is named ("DAX", "Power Query").
3. **`checks:` in frontmatter.** These name deterministic result checks the skill enables (`dax_names`,
   `sql_parse`, `no_select_star`). The checks live in `results.py`, not in Markdown.

**Data & AI pack: proposed skills (fewest that keep boundaries clear):**

| Skill | Covers | Notes |
|---|---|---|
| `data.dax-measures` | DAX measures, filter vs row context, `CALCULATE`, iterators, time intelligence, variables, `DIVIDE`, performance patterns | Priority 1 |
| `data.power-bi-modeling` | Star schema, relationships, cardinality, cross-filter, date tables, RLS, TMDL, Power Query/M, model performance | Priority 1; Power Query could split out later if it grows |
| `data.dashboard-storytelling` | KPI definitions, visual choice, layout, narrative | Overlaps `output-formatting`; keep small |
| `data.sql` | Generation, joins, windows, CTEs, dialects, execution plans, safety (no destructive statements without a guard) | Priority 1 |
| `data.python-analysis` | pandas, NumPy, EDA, cleaning, statistics, visualisation, reproducibility | `development.scripting-automation` keeps file automation; cross-reference, don't duplicate |
| `data.data-engineering` | ETL/ELT, incremental loads, data quality, schema validation, monitoring | |
| `ai.machine-learning` | Features, evaluation, leakage prevention, splits, MLOps basics | |
| `ai.llm-applications` | RAG, embeddings, evaluation, prompt and tool design | |

**Creative pack:** extend rather than add.
- Product photography goes into `creative.image-generation`, as a product dimension set.
- Cinematography goes into `creative.video-generation`.
- Image editing goes into `image-generation`, with an `actions: [transformation]` path.
- Three.js and WebGL become one new `development.creative-webgl`, because `frontend-development` is about
  product UI.

That's **8 + 1 new skills, 3 extended**.

Every new skill needs:
- examples that route, plus must-not-route cases;
- `defaults` in EN and FR;
- no invented counts;
- tool facts that cite `tools.json` entries checked against official docs.

## 5. MCP Hub and Power BI

**What the hub gives already:**
- SSRF-safe remote connections;
- encrypted tokens;
- per-tool allow switches, off by default and re-disabled when a definition changes;
- logs without payloads;
- untrusted-output handling.

That is the right base.

**What it lacks for Power BI:**
1. **OAuth (Entra)**. Bearer tokens are pasted by hand today, and Microsoft's hosted endpoint uses Entra OAuth
   without dynamic client registration, so UNI needs a pre-registered app. Refresh tokens stay server-side,
   encrypted.
2. **Tool classes**. Tag tools as `metadata`, `query` or `write` from a reviewed allowlist per known server, not
   from the server's own hints, which the hub already labels as claims. `write` can't be enabled for engine use
   at all.
3. **Sync into a project**. A metadata tool's output goes through the same TMDL/schema extractor and safety
   filter, and becomes `context_facts` with `source = mcp:<server>`.
4. **Engine use**. Still only by explicit user action ("Sync schema", "Check this DAX live"), never during a
   Quick optimization.

Local stdio servers (Microsoft's local Power BI server) can't be reached from the hosted API. That's the same
companion question as §3.3.

## 6. Security and privacy risks

| Risk | Mitigation |
|---|---|
| Cross-user or cross-project leakage | `user_id` + `project_id` on every row and query; tests that a second user gets 404 for every route (the existing pattern) |
| **Project context sent to the LLM provider** (the hosted NVIDIA trial in development, a paid provider later) | Per-project `send_to_ai` consent, default off. Without it, only the local engine uses project facts. State the provider in the UI. **Unresolved: the NVIDIA trial terms for customer data. Treat them as not approved for real customer data.** |
| Prompt injection from uploaded files or MCP output | Only extracted structured facts enter the prompt; names capped and filtered; doc text quoted in a delimited data block; MCP output already treated as untrusted |
| Sensitive data in CSVs, docs, query results | Headers and types by default, no cell values; secret and PII scan on upload (keys, tokens, emails, phone numbers, IBAN-like strings) with a block-or-confirm step; DAX live check keeps only error or no error |
| Over-broad Microsoft permissions | Delegated user identity only (no service principal, which also sidesteps the RLS caveat); read scopes only; metadata tool allowed by default, query tool opt-in, write never |
| Stale context | `extracted_at` shown with every fact; re-sync button; resources expire per project retention; a fact's hash changes, so its derived facts are replaced |
| Retention and deletion | Project delete cascades; account export and deletion include projects; raw text optional and capped |
| Auditability | `AuditLog` for upload, sync, live check and consent changes, without content |
| Extension scope creep | Extension shows project names and sends `project_id`; it never reads files or pages beyond the composer and, later, a user-selected answer |

## 7. Smallest valuable Data & AI MVP

**MVP = intent fixes + 3 skills + a file-based project with TMDL and SQL DDL + schema-name checks on the prompt
and on a pasted answer.**

1. Intent:
   - "calculate / measure / DAX / Power Query / SQL / query / pandas / train / RAG" map to the right action and
     a `data` or `ai` domain;
   - DAX and SQL deliverables are code, not text;
   - "Optimize this SQL query" with nothing pasted becomes `ask_first`.
2. Skills: `data.dax-measures`, `data.power-bi-modeling`, `data.sql`.
3. `tools.json` with Power BI, DAX, M, TMDL and 3 SQL dialects, each fact sourced.
4. Projects:
   - create and delete;
   - upload `.tmdl` files and `.sql` DDL;
   - deterministic extraction;
   - retrieval into `ContextReport`;
   - `project_id` on `/v1/optimize`;
   - dashboard Studio project picker. The extension picker waits.
5. Validation: `schema_name_unknown` on the prompt; a `/v1/results/check` endpoint for pasted DAX or SQL.

Out of the MVP: live Power BI, the companion, CSV sample rows, LLM extraction, embeddings, creative projects,
and the 5 remaining data/AI skills.

## 8. Relation to phases 4, 5 and 6

| Old phase | Status | In this roadmap |
|---|---|---|
| 4: targets (`TargetProfile`, load `targets.json`) | Not started | Do first, unchanged: it is the "Model Intelligence" layer and is small |
| 5: local fallback rewrite | **Mostly done in phase 2** (verbatim prompt, skill defaults, EN/FR, no meta) | Close it after review; the leftover gap (no image enrichment for a "write me a Midjourney prompt" request) moves to backlog |
| 6: regression suite + A/B harness + one bounded run | Regression done offline (phase 2 tests); harness not started | Do second, extended with data tasks, so the MVP is measured against a baseline |

## 9. Roadmap and acceptance criteria

Every phase:
- ends with build, typecheck, pytest and ruff green;
- is reviewed before it starts;
- adds nothing to Quick latency when no project is selected.

| # | Phase | Size (focused sessions) | Acceptance criteria |
|---|---|---|---|
| 4 | Targets | 1–2 | `targets.json` loaded; capability lines and limitation warnings come from it; no unsupported syntax per target in tests; existing tests green |
| 6a | Eval harness (no live run yet) | 2 | Same target and settings for original vs upgraded; deterministic graders: SQL executed on a local SQLite/DuckDB fixture, DAX names checked against a fixture TMDL, pandas run on a fixture CSV in a sandboxed subprocess (no network, temp dir, dev-only); creative cases scored by hand with a written rubric; `--dry-run` works offline |
| 7 | Data intent + 3 skills + `tools.json` | 2 | The 5 baseline prompts in §0 route to the right action, domain and skill; ≥ 20 new routing cases (en/fr/ar/Darija) incl. must-not-route; local output for DAX asks for code and invents no names (test) |
| 8 | Project Context (file-based) | 3–4 | TMDL and DDL fixtures parse to the expected facts (golden files); retrieval picks the right table, measure and date table on ≥ 15 labelled requests; context stays within budget; second-user access returns 404; injection fixture text never reaches the instruction block; Quick p95 without a project unchanged; with a project, retrieval < 20 ms on a 500-column fixture |
| 9 | Result validation (pasted) | 2 | Unknown names flagged with 0 false positives on a fixture set of correct DAX/SQL answers; SQL parse errors reported per dialect; report lists what wasn't checked |
| 6b | One bounded A/B run | 1 + run time | ≤ 30 tasks (15 data, 15 creative), one target model; measured: SQL execution success, invented names, requirement preservation, failed generations; reported as measured, no extrapolation |
| 10 | Power BI live read-only (after a docs re-check and your approval) | 3–5 | Entra OAuth in the hub; schema sync into a project; write tools can't be enabled for engine use; live DAX check keeps no data values; tested against your own tenant only |
| — | Companion | gate | Only if 6b or users show Desktop live checks are needed |

## 10. Latency, infrastructure, cost

- **Latency:**
  - intent, routing and the tool lookup are rule-based (about 1 ms today);
  - retrieval is deterministic and in memory per request (target < 20 ms);
  - the real cost is extra input tokens, up to about 800 in Quick and 2,500 in Deep, which raises provider
    time somewhat;
  - not measured yet: phase 8 measures it against the current Quick p95 of 8.3 s (holdout set, 2026-11-25).
- **Infrastructure:**
  - the existing Postgres (SQLite in development) holds projects, resources and facts;
  - no object storage while raw text is capped;
  - no vector database, queue or new paid service.
  - New Python dependencies to evaluate: `sqlglot` (SQL parsing), maybe `pyarrow` only for step E.
- **Cost:**
  - no new fixed cost;
  - per-optimization provider cost rises with the context tokens (proportional, to be measured);
  - Microsoft-side requirements fall on the user's tenant (permissions, tenant settings, possibly capacity for
    the Arrow API, which is unresolved).
  - The bounded A/B run uses the free NVIDIA endpoint unless you approve otherwise.

## 11. Differentiation: what UNI can do that a single assistant doesn't, and how to show it

Major assistants have per-vendor project memory, and Microsoft has Copilot inside Power BI. I didn't check their
current features in this audit, so I make no claims about them here. UNI's defensible value is narrower and
measurable:

1. **One verified project context, usable in any assistant.** The same schema and KPI definitions reach
   ChatGPT, Claude or Gemini without re-explaining them. Measure: tokens of repeated context avoided, and errors
   from missing context.
2. **Deterministic checks the assistants don't run on your schema.** Unknown names, SQL that doesn't parse, a
   changed constraint. Measure: invented columns per answer, original vs upgraded.
3. **Vendor-neutral expertise.** The same DAX or SQL skill works whatever assistant the user pays for.

**Where UNI adds little:**
- inside Power BI with Copilot licensed;
- inside an agent already connected to Microsoft's MCP server.

UNI shouldn't compete there. The evaluation should include one such case to check this honestly.

## 12. Challenges to the proposal

- **Six layers as six components is more structure than the problem needs.** Four of them are today's stages.
  Name them in docs, not in code.
- **"Context Intelligence" across files, code, tools and preferences in one step is too big.** Start with the
  two highest-value resource types (TMDL, SQL DDL), which parse deterministically. Code repositories and brand
  PDFs come later.
- **The tool registry should stay small and sourced.** An entry earns its place when a skill or check uses it.
- **Result validation can only be as good as what the user pastes back.** Reading assistant answers from the
  page is a privacy step to decide later, not a default.
- **The first Power BI "integration" should be a file, not a connection.** It reaches most of the value (real
  names) with none of the licensing, tenant-setting or companion risk.
- **Creative and data packs share the same architecture, but creative projects don't need the context engine
  for v1.** Brand guidelines can be the existing custom instructions until a measured need appears.

## 13. Open decisions for you

1. Approve the order 4 → 6a → 7 → 8 → 9 → 6b → 10, or reorder.
2. Is per-project `send_to_ai` consent (default off) acceptable, given that the development provider is the
   hosted NVIDIA trial?
3. MVP data tools: Power BI + SQL (my pick), or include Python/pandas from the start?
4. Add `sqlglot` as a dependency (MIT, to confirm)?
5. Is there a Power BI tenant you can use for step D/E testing later? Without one, phases 1–9 still deliver.
6. Still open from before: targets in v1, Darija freeze, Veo naming, manual media A/B scoring, whether to read
   the Midjourney, Kling and Seedance docs.
