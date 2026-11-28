# The optimization engine

Code: `apps/api/app/engine/`. Entry point: `pipeline.run()`.

## Modes

| Mode | Model calls | Path | Budget |
|---|---|---|---|
| **Quick** | 1, or 2 when validation fails | interactive model (Bolt) → deterministic validation → one repair call only on a hard failure | 10 s hard, 5 s target |
| **Deep** | 2 to 2 + 2N | advanced model (Super-VL, then Nano-omni) → validation and repair → quality review by a *different* model → bounded refinement | 30 s hard, 25 s target |
| **Auto** (default) | | Deep when the prompt's complexity is high, Quick otherwise | |

The API also accepts `professional` (read as auto) and `advanced` (read as deep) from older clients; stored profiles are mapped the same way. Quick writes with the quick prompt style (intent-analysis is the only core skill, at most 2 domain skills), Deep with the advanced style.

**Same idea. Better prompt. Better result.** The upgraded prompt keeps the user's idea and every detail they gave, adds what an expert would decide for what they left open, and reads as a direct request to the target AI. It is not a template: no forced sections, no notes about the prompt, no "write a prompt" unless the user asked for one.

**A result that fails validation is never returned as a success.** Its `validation.status` is `failed`, the problems are listed, the UI shows a red "Failed validation" panel, and the apply button becomes "Apply anyway". The model's own score never overrides validation.

## Steps

1. **Intent analysis** (`intent.py`): task type, domain, audience and output hints, language, and which context is missing (audience, timeline, what's being sold…). Rule-based, no AI call. It also works out the **primary action**, the thing the user wants handed back: execution (build something that works), generation (finished content), design, planning, analysis, explanation, debugging or transformation (rewrite, translate, summarise). The earliest action verb wins ("Build a dashboard to analyse churn" is execution). Generic verbs (write, create, make, fais, sawb, اكتب) take their class from their object ("Create a logo" is design, "Write a business plan" planning, "Create a website" execution). With no verb, a reported fault ("my app crashes", "ma khdamch", "يتوقف") means debugging; otherwise the object decides, and a bare question means explanation. Words that are also nouns ("plan", "design", "code") count as verbs only where a verb goes. It also records **missing required input**: "Fix my code", "Résume ce document" or "ترجم هذا النص" with nothing pasted. That sets the execution policy to `ask_first`; anything else is `proceed`. Skill routing still uses `task_type`, so the routing sets are unchanged. It also records the **modality** (text, code, image, video, motion, audio: what comes back), from the first noun after the verb ("Write a script for my YouTube video" is text, "Animate my logo" motion), **wants_prompt** (the user asked for a prompt, e.g. "a Midjourney prompt for…"), and **user_structure** (the user wrote several lines or named sections).
   - **Format policy** (`formats.py`): media → prose; explanation, rewrite and debugging → prose; user structure or more than 80 words → structured; planning and research → structured; a non-trivial build → structured; other code (a DAX measure, a SQL query, one function) → prose; anything else (short copy) → prose followed by the deliverable. Platform notes about XML tags or Markdown only reach the compiler for structured prompts.
   - **Limitation warnings**: when the target can't make the modality (an image on Claude unless it's vector work, video on ChatGPT or Claude, audio where `creates_audio` is false), the response's `warnings` say so. The prompt itself never mentions the limitation. Generic target: no claim. `wants_prompt`: no warning.
   - **Target profiles** (`adapters.py`, phase 4) are loaded from `targets.json`, where every field cites the vendor's page and a date. Only fields with basis `page` become claims; `page_summary`, `examples`, `not_found` and `blocked` stay unknown, and UNI then says nothing either way. DeepSeek, Le Chat and the generic target aren't in the file and make no claims. Targets: the assistants (ChatGPT, Claude, Gemini, Perplexity, Grok, DeepSeek, Le Chat) and the media tools Nano Banana, Kling, Higgsfield and ElevenLabs (picked in the dashboard Studio). For a media tool the prompt is the description itself: no "create the image" line, and the compiler gets the vendor's own page-based prompting notes. Extra warnings: a request the tool doesn't make (text on Nano Banana), and a clip length outside the documented range; the prompt keeps the user's value. **ElevenLabs** text to speech uses `target_syntax`: the output is the words to be spoken, unchanged, with delivery as `[audio tags]` (Eleven v3/v4), never plain-text stage directions or SSML `<break>`; the local engine returns only the words the user quoted, and a note says to pick the voice and model in ElevenLabs. Midjourney, Veo and Seedance profiles exist in the file but aren't selectable until their docs are verified.
   - **Data and AI** (2026-11-27): the `data` domain (SQL, DAX, Power BI, Power Query, TMDL, star schema, semantic model, named databases; French and Arabic forms) and the `ai` domain (machine learning, training a classifier, data leakage, RAG, embeddings, fine-tuning). The bare words "data" and "model" don't count, so "a LinkedIn post for our data team" or "a model photoshoot" stay where they were. SQL moved from software to data. A DAX measure, SQL query or calculated column is code. A code-edit verb (optimize, refactor, fix, speed up, optimise, accélère…) in front of a code object ("Optimize this SQL query") is a transformation of code, and with nothing pasted it asks for the query first.
   - **Professional Tool Registry** (`tools.py`, `tools.json`), separate from the target profiles: the professional tools a request names (Power BI, DAX, Power Query M, TMDL, PBIP, SQLite, PostgreSQL, SQL Server, MySQL, MariaDB, BigQuery, Snowflake, DuckDB, pandas, scikit-learn, Python), detected by alias in order of appearance and returned as `analysis.tools`. Like `targets.json`, a fact is a claim only with basis `page`, a source URL and a checked date; most tools have no facts yet and are there for detection only.
2. **Skill routing** (`router.py`, `skills.py`): every `skills/<category>/<id>/SKILL.md` is loaded at start-up (frontmatter: id, name, category, version, keywords, description; body: the instructions). Each skill gets a score from keyword and intent matches (a keyword's last word also matches its plural); the top domain skills above a threshold are activated. A skill with `activation.actions` only activates for those primary actions. Core: intent analysis in every mode; prompt architecture, context and constraints in professional and advanced; clarification, output formatting and task decomposition only when the user's words call for them. The user's preferences override this: *Always* forces a skill in, *Never* keeps it out.
3. **Prompt architecture** (`architect.py`): builds the system prompt from the activated skills' enrichment guidance, the depth (quick, professional, deep) and the format policy, and asks the provider for the upgraded prompt as JSON against a schema. The system prompt carries an **intent contract**, the same in Quick, Deep and Auto and in every repair and refinement call. It names the primary action and the user's own verb, and the deliverable ("complete, runnable code and files", "the finished content"). It lists the stand-ins the deliverable must not be turned into (a specification, feature list or plan instead of the build; an outline instead of the letter; a brief instead of the design). And it carries one execution policy, never both. Under `proceed`, the assistant chooses sensible defaults, states them, and delivers; the prompt holds no questions for the user (UNI shows at most two optional ones beside it). Under `ask_first`, the prompt keeps the full request with a marked placeholder ("[paste the code here]"), and the missing item becomes a clarifying question. When the target platform is known, one line fits the deliverable to it. The line follows the modality: targets that make images are asked for the image itself; Claude gets SVG in an artifact only for vector work (logo, icon) and nothing for a photo (the warning covers it); video and audio targets are asked for the video or audio itself; motion on a target without video gets layers, keyframe timings and easing; UI design becomes a working prototype. Code goes into ChatGPT's canvas or a Claude artifact, and Perplexity cites sources. For the generic target, nothing is claimed. Deep's approach section orders the work, never replaces it, and the evaluator scores intent preservation 3 or lower for a downgraded deliverable. For a data request in code the contract adds a **Data rule**: keep every table, column and measure name exactly as the user wrote it, have the assistant use only those, and turn any other name it needs into a clearly marked placeholder for the user to replace; the prompt never contains a made-up schema. The named tools reach the compiler as `tools_named`.
4. **Deterministic validation** (`validation.py`), no model call, about 1 ms. It compares the result with the user's prompt:
   - **Code references** (data requests in code only): every DAX-style reference the user wrote (`'Date'[Date]`, `Sales[Amount]`, `[Total Sales]`) must come back exactly, quotes and brackets included; otherwise `entity_missing` (hard).
   - **Names:** people, companies, brands, places and tools (capitalised and CamelCase sequences, Latin words inside Arabic text, quoted text, and a gazetteer of Moroccan cities, platforms and products with their Arabic and Latin spellings). A Latin name written in Arabic script counts as kept when its consonant skeleton matches, word for word (Nador ≈ الناظور).
   - **Numbers, currencies and units:** Arabic-Indic digits and thousands separators are normalised. Darija letter-digits (3afak, n2ajjel) are not numbers. Every number the user wrote must survive. A number the user didn't write falls into one of three tiers, decided from its context:
     - **Changed user value** (hard, `constraint_changed`): the user gave a duration, aspect ratio, resolution, frame rate, focal length, pixel size, timing, version or count, and the result replaces it ("10 secondes" → "8 secondes", 9:16 → 16:9) or goes past it (15 s when the user said 10). Shorter parts of a duration (0–4 s, 4–10 s) are not a change. The same value in another unit counts as kept (1 minute = 60 seconds).
     - **Expert recommendation** (soft, `value_suggested`): a value for one of those dimensions that the user left open ("85mm", "24 fps", "1080p", "768px", "Python 3.12", "scale from 92% to 100%"). It is kept, and the user sees "UNI suggested …". Lengths and counts the user didn't set stay `number_added_format` (soft).
     - **Unsupported claim** (hard, `claim_invented`): a price or other currency amount, a percentage that isn't a setting, a count of customers, followers, orders or awards, a founding year ("since 1987"), years of experience, a rating, an "x times faster", a date, or a claim phrase such as "award-winning", "#1", "clinically proven" or "studies show". A claim the result only quotes or forbids ("no superlatives such as « n°1 »") doesn't count. The repair removes it and never asks the user for it.
     - Any other added number is soft (`number_unverified`), so the user can check it.
   - **Explicit constraints:** negations ("without", "no", "sans", "pas de", "بدون", "بلا", "ما…ش") must survive. In Arabic script, a change of verb form still counts (نذكر ≈ تذكرش).
   - **Language:** English, French, Arabic and Moroccan Darija, in Arabic or Latin script, plus mixed French-Darija. Darija may be answered in Darija or Arabic; mixed French-Darija also in French.
   - **Intent drift** (soft): the result shares little wording with the prompt.
   - **Deliverable** (hard, when the analysis is given): `intent_downgraded` when a request verb asks for a stand-in that the user didn't mention ("Provide a detailed feature specification", "Rédige un cahier des charges", "قدم مواصفات") and nothing else in the prompt still asks for the build. `unneeded_questions` when the prompt makes the assistant ask the user first though nothing required is missing. A negated instruction ("Do not ask clarifying questions", "Ne me pose pas de questions") doesn't count. Polite requests ("Please specify…", "Merci de préciser…") are ignored for generation and transformation, where they are usually part of the text being drafted. `contradictory_instructions` when it says both "ask me first" and "assume and proceed". A questions section inside the prompt (`## Clarifying questions`, `<clarifying_questions>`, `## Questions de clarification`, `أسئلة توضيحية`) is moved to `clarifying_questions` after every compile, repair and refinement, unless the user wrote one.
   - **The result is the instruction itself:** `prompt_about_prompt` (hard) when the result asks the assistant to write a prompt ("Write a detailed image prompt…", "Deliver: image prompt") and the user didn't ask for one; "…, not a prompt" doesn't count. `meta_leakage` (soft) for notes about how UNI compiled the prompt ("sans plan, sans étapes et sans questions", "state your assumptions", "do the work now", "the user's intent"); Deep removes them in a refinement round even when the review score is already high, and keeps the cleaned version if it scores at most 0.5 lower. `section_overuse` (soft) when a short request for content, media or a rewrite comes back split into two or more headings or tags; software builds and research are exempt. Since phase 2 "short request" means the format policy said prose.
   - No repair instruction tells the assistant to ask the user, unless required input is missing.

   Hard issues trigger **one repair call** with exact instructions ("Keep “Fes” exactly as the user wrote it"). The repair is kept only if it has fewer hard issues; otherwise the first result is returned, flagged. A repair only starts with 2.5 s of the hard deadline left.
5. **Deep only: independent review and refinement** (`evaluator.py`). A second model scores the draft on eleven criteria (intent preservation, better result, expert enrichment, clarity, domain relevance, instruction precision, constraint compliance, model compatibility, conciseness, no notes about the prompt, no invented facts). Sections are not rewarded for their own sake. The router is told to exclude the model that wrote the prompt; if no other model is available, the response says the score is self-assessed. Below 8.0 it refines, up to `UNI_ENGINE_MAX_REFINEMENTS` times (default 2). A refinement that breaks validation is rejected, whatever its score.
6. **Adapter** (`adapters.py`): small per-platform formatting differences (ChatGPT, Claude, generic).

## Providers

`providers.py` defines `LLMProvider.generate_json()` (plus `name`, `model`, `paid`, `credentials`, `configured`). Every call returns tokens, latency and the provider's name, which the pipeline sums into `usage` (`input_tokens`, `output_tokens`, `calls`, `provider_ms`) and stores, with the model, on each optimization event.

| `UNI_ENGINE_PROVIDER` | Class | Cost | Notes |
|---|---|---|---|
| `local` (default) | `NullProvider` | none | No external call. The local engine answers. |
| `nvidia` | `ModelRouter` (`model_router.py`) over `OpenAICompatibleProvider` (`openai_compat.py`) | free developer access | NVIDIA hosted API via the official `openai` SDK, one model per request picked by the router. `UNI_ENGINE_ROUTING=fixed` uses `NVIDIA_MODEL` only. Development and evaluation only |
| `anthropic` | `AnthropicProvider` | paid | Claude via the official `anthropic` SDK |

**Fallback order:** the chosen provider, then the labelled local engine. A paid provider joins the chain (`ChainProvider`) only when `UNI_ENGINE_PAID_FALLBACK=true`, and only for retryable failures (auth, rate limit, outage, unusable output). A refusal is never retried elsewhere.

### NVIDIA (OpenAI-compatible)

- Settings: `NVIDIA_API_KEY`, `NVIDIA_BASE_URL` (default `https://integrate.api.nvidia.com/v1`), `NVIDIA_MODEL`, `UNI_NVIDIA_REASONING_EFFORT`, `UNI_NVIDIA_MAX_TOKENS`, `UNI_NVIDIA_TEMPERATURE`, `UNI_NVIDIA_TIMEOUT_SECONDS`. All are read from the process env or `apps/api/.env`.
- **Structured output.** Support differs per model, so each request walks a ladder: `response_format` json_schema, then json_object, then instructions only, then instructions without optional parameters (such as `reasoning_effort`). A 400/422 moves one step down; the first accepted step is remembered per model. In every mode the system prompt carries the JSON Schema, and the reply is parsed defensively: `<think>` blocks and code fences are stripped, and required keys are checked.
- **Reasoning.** Reasoning arrives in `reasoning_content` and is ignored; only `content` is parsed.
- **Errors.** 401/403 → `auth`, 404 (unknown model) → `bad_request`, 429 → `rate_limited`, timeouts → `timeout`, connection failures and 5xx → `unavailable`, cut-off or empty replies → `invalid_output`, content filter → `refused`.
- **Deadlines.** Every call takes an optional `Deadline`: it becomes the SDK's per-request timeout and is enforced again with `asyncio.wait_for`, so no call outlives it. In fixed mode the SDK still retries `UNI_NVIDIA_MAX_RETRIES` times inside that deadline; the router builds its models with no SDK retries and fails over instead.
- **Per-model settings.** `reasoning_effort`, `max_tokens`, `timeout_s` and `extra_body` (for example `{"chat_template_kwargs": {"enable_thinking": false}}`) come from the registry. `extra_body` is an optional parameter, so the ladder's last step drops it.
- **Model discovery.** `uv run python -m app.engine.nvidia_models` lists chat models with the catalog's own capability flags and checks `NVIDIA_MODEL` (`--check` exits 1 if it's missing). The API also checks the model in the background at start-up and logs the result. Seen on 2026-11-25: Kimi (`moonshotai/kimi-k3.1-pro`, flagged structured output) and five Nemotron models; **no DeepSeek, Qwen or Llama chat models** were listed.
- **Terms.** The hosted endpoint is governed by NVIDIA's API Trial Terms of Service. The API refuses it when `UNI_ENV=production` unless `UNI_NVIDIA_HOSTED_IN_PRODUCTION=true`. Pointing `NVIDIA_BASE_URL` at a licensed, self-hosted NIM is not affected. Read the current terms before any production use.
- **Production.** The same class serves any OpenAI-compatible endpoint (self-hosted NIM, vLLM, another vendor) with a different base URL, key and model. A non-OpenAI vendor is one more class implementing `generate_json`.

### Real-time budget

Set in `routers/engine.py` when the request is accepted:

- `UNI_ENGINE_DEADLINE_MS` (10 000) is the hard limit for every AI call of a Quick optimization. When it passes, the labelled local engine answers.
- `UNI_ENGINE_TARGET_MS` (5 000) is its soft limit, for optional steps.
- `UNI_ENGINE_DEEP_DEADLINE_MS` (30 000) and `UNI_ENGINE_DEEP_TARGET_MS` (25 000) do the same for Deep. The review and refinement rounds only start with at least 1.5 s of the target left; otherwise the response is scored with the rule-based checks and says so: "Scored with rule-based checks to stay within the time limit."
- Each call tells the router how much time is left (`budget_ms`), so it skips models that can't answer in it. The repair call is not filtered this way, since it is short (one measured repair took 1.0 s); the hard deadline still bounds it.

Measured on the hosted API, output tokens dominate a call's time, and thinking multiplies them. Two things follow from that. The registry turns thinking off for interactive models. The compile schema also caps the metadata lists (at most 4 items, each under 12 words), so a model spends its tokens on the optimized prompt.

### Model router

`model_router.py`, used when `UNI_ENGINE_PROVIDER=nvidia` and `UNI_ENGINE_ROUTING=auto` (the default).

- **Capability registry** (`app/engine/models.json`, edited by hand): for each model, the tier, its roles (`interactive` for Quick, `advanced` with an `advanced_rank` for Deep), the languages it may serve (`languages`, empty = all), `excluded_reason`, request settings and a default latency. As approved on 2026-11-25:

  | Model | Quick | Deep | Notes |
  |---|---|---|---|
  | Bolt e4b | default | 3rd | thinking off |
  | Lightning 30b | fallback, en/fr only | | answered Arabic/Darija in the wrong language 25-50% of the time |
  | Super-VL 120b | | 1st | best Arabic and Darija; p95 21 s |
  | Nano-omni 30b | | 2nd (not Darija: 75% language hits) | |
  | Ultra, Kimi, GLM-flash, MiniMax-flash | excluded | excluded | timeouts or > 13 s; probed, never routed |
- **Measured scores** (`app/engine/model_scores.json`): written by `benchmark_providers.py --models registry --write-scores`. They hold the quality composite per language and the per-call compile latency.
- **Live metrics:** a ring buffer of latencies (p50, p95), success rate over the last 20 calls, and a rule-based quality average. The quality average is fed by the pipeline from the heuristic evaluation minus 0.15 per hard validation issue, so models don't grade themselves. Metrics are saved to `apps/api/.cache/router_metrics.json` (git-ignored) and reloaded at start-up.
- **Selection.** Candidates must be in the request's pool (interactive or advanced), configured, serve the purpose (compile, evaluate or refine) and the prompt's language, and not have an open breaker. Then:
  - **Quality floor.** The measured quality for the prompt's language must reach `UNI_ROUTER_QUALITY_FLOOR` (0.80), however fast the model is. The floor applies to measured quality; reliability only orders, so one timeout never removes a good model. A model up to 0.10 under the floor stays in the plan as a **last resort**, after every model that meets it. Before this, live quality for Arabic and Darija dropped to 0.75–0.78 on every interactive model. Those plans were then empty, and every such Quick request went to the local engine with "provider unavailable".
  - **Language gate.** The measured share of answers in the prompt's language must reach `UNI_ROUTER_MIN_LANGUAGE_OK` (0.90). This is what keeps Arabic and Darija off Lightning.
  - **Time.** A model whose expected latency is above the time left is skipped.
- **Ranking, Quick: the quality band.** Among models within `UNI_ROUTER_QUALITY_BAND` (0.03, 3 points) of the best `quality × reliability`, the fastest goes first; the rest follow by quality. Speed never buys more than 3 points. **Deep:** by the registry's `advanced_rank`, then quality. Unmeasured models only come after measured ones.
- **Independent evaluator.** `hint.extra["exclude"]` removes models from the plan (the compiler, for Deep's review), unless that would leave none.
- **Identity.** Results carry the registry id, not the name the endpoint reports (NVIDIA serves Super-VL as `private/nvidia/nemotron-3.5-super-120b-a12b`), so feedback, exclusion and the UI agree. The served name is kept in `served_model`.
- **Circuit breaker** (per model): two consecutive health failures (timeout, unavailable, rate limit or auth) open it for 60 s. After that it is half-open: one trial request. A failed trial doubles the cooldown, up to 900 s. Unusable output lowers the model's reliability but doesn't open the breaker.
- **Fallback.** Each attempt is capped by the model's `timeout_s` and by what is left of the request deadline, so a second model still fits. A refusal is never sent to another model. When no model is left, the error goes up and the pipeline answers with the labelled local engine.
- **Prober.** Every `UNI_ROUTER_PROBE_INTERVAL_SECONDS` (300; 0 turns it off) the prober sends a tiny request to models whose breaker is ready for a trial, and to excluded models. Probes use free trial quota. Probing an excluded model measures it without routing to it; promoting it is a registry change, made after a benchmark.
- **Status:** `GET /health/engine` returns each model's breaker state, rank, quality and its source, latency, success rate and probe results. It returns no keys and no prompts. `/health` reports `routing: auto | fixed`.
- **Paid models** are never part of the router. With `UNI_ENGINE_PAID_FALLBACK=true`, Anthropic comes after the whole router, as before.

### Anthropic

`AnthropicProvider`: model `UNI_ENGINE_MODEL` (default `claude-opus-5-5`), effort `UNI_ENGINE_EFFORT` (default `low`), structured JSON output, server-side model fallback. The key is read from `ANTHROPIC_API_KEY` (process env or `apps/api/.env`) and passed explicitly. Without one, the SDK's own resolution is tried at request time and `/health` reports `credentials: sdk_default_unverified`. Any SDK-side failure becomes a local fallback, never a 500. Not required for development.

### Local engine

`local.py`: a deterministic upgrade from the same analysis, skills and format policy, following the same philosophy. The user's sentence is kept word for word. For prose it adds the skills' `defaults`: one expert sentence per dimension the user left open (composition, light, palette… for an image; camera move and pacing for a video; hook and call to action for copy), skipping a dimension the user already covered ("golden hour" covers light) and, for media, any default that isn't for that modality. A default can also be limited to some primary actions (`actions`) and to requests that contain one of its words (`when_any`): the DIVIDE sentence only for a ratio or growth measure, the date-table sentence only for a time measure. For a data request it asks the assistant to use only the table, column and measure names given and never adds any itself. Quick adds 2, the other modes 4. Then one closing line for the action ("Give the finished advertisement, ready to use.") and the capability line for the target. Structured prompts (builds, plans) get context, instructions, the user's constraints and output in XML tags or Markdown. Under `ask_first` it keeps a placeholder ("[paste the code here]") and one line asking for it. No "Deliver:", assumption or "do the work now" lines. English and French defaults exist; other languages get English guidance and a warning. Every response carries `engine_mode: "ai" | "local"` (and `provider`), with a warning when it fell back, and the UI labels it ("Local engine · no AI call").

No API key ever reaches a browser client.

## Benchmark

`evaluations/benchmark_providers.py` runs the full engine (intent, router, architect, evaluator) on 16 cases in `evaluations/cases_multilingual.json`: four each in English, French, Arabic and Moroccan Darija (Arabic and Latin script). It reports, per model and per language:
- whether structured output worked
- skill precision and recall against the expected skills
- intent-language accuracy
- facts kept
- output language
- invented numbers
- the engine's own quality score (graded by the same model, so self-assessment)
- latency and tokens

```powershell
cd apps/api; uv run python ../../evaluations/benchmark_providers.py --dry-run
```

```powershell
cd apps/api; uv run python ../../evaluations/benchmark_providers.py
```

```powershell
cd apps/api; uv run python ../../evaluations/benchmark_providers.py --models registry --write-scores
```

The first command needs no network. The second auto-discovers DeepSeek, Kimi, Qwen, Llama and Nemotron models; it needs `NVIDIA_API_KEY` and makes 2 calls per case. The third runs every interactive model in the router's registry with its own settings (30 s per call, no retries). It only probes the excluded models, and writes `app/engine/model_scores.json` for the router. Each case also records the compile and evaluate call times separately, since the router plans per call. Results go to `evaluations/results/`.

Local-engine baseline (dry run, 2026-11-25):
- 100% of facts kept, but output in English for every non-English prompt.
- Router recall of expected skills: 75%.
- Router gaps: market research next to deep research, creative direction next to image generation, audience research for brand positioning, debugging for an Arabic bug report, and no domain skill at all for the Darija brand prompt.

## Measuring the engine

`evaluations/measure_engine.py` runs the 16 holdout prompts (`evaluations/cases_validation_holdout.json`, with names that aren't in the gazetteer) through the shipped engine. It is small and free, not the full benchmark:

```powershell
apps/api/.venv/Scripts/python evaluations/measure_engine.py --runs quick,baseline,deep
```

`baseline` is the previous interactive path (compile + model evaluation, Bolt) on the same prompts. Facts are checked against a hand-written must-keep list per case. Results go to `evaluations/results/engine-*.json`; the write-up is `evaluations/results/engine-quick-deep-2026-11-25.md`.

`evaluations/measure_intent.py` measures intent preservation end to end on `evaluations/cases_intent.json`: 36 prompts, the 8 action classes in English, French, Arabic and Darija, plus 4 prompts whose required input is missing. It runs Quick on every case, and Deep and Auto on samples. A judge model (`nemotron-3-nano-omni`, which never compiles) then reads only the original and the optimized prompt, and names the deliverable the prompt asks for. A case passes when that deliverable matches the label, and when the prompt neither contradicts itself nor (with nothing missing) makes the assistant ask questions first. The validator's own verdict is recorded too, but the pass rate uses the judge alone. Write-up: `evaluations/results/intent-preservation-2026-11-26.md`.

```powershell
apps/api/.venv/Scripts/python evaluations/measure_intent.py --tag after
```

### A/B harness (phase 6a)

`evaluations/run_ab.py` measures the result, not the prompt: the same target AI, with the same settings, answers the original request (arm A) and UNI's upgraded prompt (arm B). 19 cases in `evaluations/ab/cases.json` cover Creative, Software and Data in English and French. `prompt_checks` grade intent preservation on B's prompt; `output_checks` grade both answers with deterministic graders (`evaluations/ab/graders.py`): SQL is run read-only on the synthetic `fixtures/sales.sql` (with a step limit) and its rows compared with a reference query; DAX names are checked against the synthetic `fixtures/sales.tmdl` model; Python is compiled, and its asserts run in a sandboxed subprocess only with `--exec-code`; spoken words must stay verbatim; counts must match; a request with a missing input must be asked about, not invented. Length and heading counts are reported as information and never scored. Media cases (image, voice, video tools, a React UI) are manual: a person runs both prompts in the real tool. Each run writes `run.json`, `report.md` and a blind sheet (`blind.md`, `scores.csv`, `key.json`) for usefulness, intent and correctness scoring; `--score DIR` un-blinds a filled sheet.

```powershell
cd apps/api; uv run python ../../evaluations/run_ab.py
```

```powershell
cd apps/api; uv run python ../../evaluations/run_ab.py --live --limit 6 --category data
```

The first is a dry run (local upgrader, no target, no network). `--recorded answers.json` grades answers pasted from a real assistant. `--live` sends both arms to NVIDIA, at most 6 cases per run, and refuses to run when paid fallback is on; `--target-model` picks a target other than the upgrader's model. `--regrade DIR` grades a saved run again with the current graders, without any model call, and keeps the first grading in `run.original.json`. First live runs (6 data cases, twice): `evaluations/results/ab-live-2026-11-27.md`.

## Response shape

`OptimizeResponse` in `schemas.py` (mirrored in `packages/shared/src/engine.ts`): `original`, `optimized`, `intent`, `context` (facts, assumptions, missing…), `skills` (id, name, category, score, reason), `evaluation` (`overall` out of 10, per-criterion scores, `method`: `model` or `heuristic`, and a disclaimer that it is an internal score), `improvements`, `clarifying_questions` (up to 3), `refinement_rounds`, `engine_mode`, `mode` (asked) and `resolved_mode` (`quick` or `deep`, what ran), `validation` (`status`: passed, repaired, failed, or skipped for the local engine; `issues` with code, severity and message; `repair_attempted`; `checked`), `evaluator_model` (Deep), `warnings`, `model`, `usage` (tokens and calls, AI mode only), `latency_ms`, `saved`.

## Adding a skill

Create `skills/<category>/<id>/SKILL.md` with frontmatter (`id`, `name`, `category`, `version`, `description`, `keywords`) and the instructions as the body. Restart the API. `apps/api/tests/test_skills.py` validates every file. Field reference: `skills/README.md`. Known gap: no pandas or machine-learning skill yet; "write a python script to clean a CSV" routes `development.scripting-automation`.
