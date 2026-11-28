# UNI Engine: direction correction, audit and implementation proposal

Date: 2026-11-26. Base: commit `d2bb7ed`. Status: **proposal only, nothing implemented.** No engine file has
changed since `d2bb7ed`.

Evidence used here:
- the code at `d2bb7ed`;
- real outputs saved in `evaluations/results/phase1-2026-11-26T12-43-31Z-engine-only.json` (96 rows, run 2);
- the skill and adapter audit from this session.

"Measured" means it comes from those runs. "Illustrative" means it was written by hand to show the target
behaviour and is not engine output.

---

## 1. The corrected product vision

UNI.AI is a **prompt upgrader**:
- The user's prompt goes in.
- What comes out is the **final instruction the target AI executes**: same idea, same subject, same action,
  same language, same facts and constraints, but enriched with the professional detail an expert would add.
  It is written in the form the target handles best.

What UNI is not:
- a template generator;
- a requirements-document generator;
- a tool that asks another AI to write a prompt.

Success is measured by the **final output the target produces**, not by how structured the prompt looks.
- Format is chosen per request.
  - An image request is usually one rich descriptive paragraph.
  - A software build may need structure.
- When the target cannot produce the requested modality, UNI keeps the request intact and tells the user
  plainly. It does not swap the deliverable for something else.

## 2. Components responsible for the observed problems

| Observed problem | Component | Evidence |
|---|---|---|
| Generic Objective / Context / Approach / Constraints / Output sections | `pipeline.py:49` `STYLE = {"quick": "professional", ...}` sends every Quick request through the **professional** guidance `architect.py:107-114` ("short labelled sections (objective, context, instructions, constraints, output)"). The "quick" guidance ("a tight paragraph") is never used in the AI path. Professional and advanced also switch on 5–7 core skills, `skills/core/*/SKILL.md` `always_in_modes` | Measured: Deep `p-fr-copy` and `p-fr-creative` came back as `<objectif>/<contexte>/<approche>/<contraintes>/<sortie>` |
| | `skills/core/prompt-architecture/SKILL.md:32-33`: a fixed order "objective, context, instructions, constraints, output format, acceptance criteria", and "Professional and advanced: short labeled sections" | |
| | `adapters.py:24-30`: the Claude note "XML-style tags such as `<context>` are idiomatic" pushes tags even for one-line requests | |
| | `local.py:176-212`: the local engine always emits objective / instructions / constraints / output / unknowns sections | Measured: every local row |
| | `skills/core/task-decomposition` is always on in Deep and adds "a numbered Approach section of 3 to 6 steps" (`SKILL.md:37`) | |
| Image request turned into "write an image prompt" | `intent.py:319` maps image words to the deliverable **"image prompt"** (and `intent.py:321` maps video to **"video script"**). That label reaches the compiler as `deliverable_guess` (`architect.py:263-274`) | Measured: local `p-en-image` says "Deliver: image prompt." |
| | `skills/creative/image-generation/SKILL.md:39`: "Produce a single descriptive image prompt, plus model-specific parameters…" is an instruction written for a prompt writer, and it is copied into the prompt the user sends | Measured: `p-en-image` and `p-ary-image` |
| | `architect.py:141-160` `platform_capability` only looks at `action_object`. That object is empty for "Generate an image of…", so ChatGPT and Gemini never get "create the image itself" | Offline check |
| Contradictory instructions | `skills/core/clarification` ("state your assumption and proceed"), `constraint-engineering` ("Don't silently resolve a contradiction. Ask."), `context-engineering` ("turn the rest into questions"): three skills with three different policies, against the single policy in `architect.py:163-200` | Earlier audit |
| | `validation.py:735`: the repair instruction for an added number says "Remove numbers… **or ask for them instead**", which reintroduces questions | |
| Meta-instructions leaking into the prompt | The intent contract wording (`architect.py:185-196`) is copied into prompts: "Fournis la vidéo prête à être utilisée, **sans plan, sans étapes et sans questions**" | Measured: Deep `p-fr-video` |
| | The proceed policy tells the compiler to "tell the assistant to choose sensible defaults, state them in one line", which produces "If the brand tone isn't specified, adopt a professional tone and propose it in one line" | Measured: Deep `p-fr-copy` |
| | Local engine: "I haven't specified: subject; …" even when the subject is given (`local.py:102-114`; `_CONTEXT_HINTS` has no hints for most `required_context` items) | Measured |
| Unsupported model-specific parameters | `image-generation/SKILL.md:21,39` mentions Midjourney `--ar` and "model-specific parameters", but no adapter says which target accepts which syntax. `PlatformId` (`schemas.py:7`) has no image, video or audio targets at all | Code |
| Subject or deliverable changed | First-match deliverable keywords (`intent.py:311-325`): "wooden table" becomes a table, "summary statistics" a summary, a Python "script" a video script. Routing false positives pull in unrelated skills | Offline check |
| Useful recommendations treated as invented facts | `validation.py:433-446` `_added_numbers`: any number above 10 that the user didn't write is a **hard** `number_invented` unless it is followed by a text-format unit (words, slides…), so "85mm", "24 fps", "768px" or "1080p" fail and trigger a repair or a "failed" status | Measured: Deep `p-ar-front` failed on breakpoints 768/375; `p-fr-script` on Python 5.1 |
| | `architect.py:211` rule 4, "no made-up … numbers", does not separate a fact from a recommendation. The evaluator (`architect.py:291`) also says "Penalize invented details" without that distinction | |
| Too much focus on structure | The compiler role (`architect.py:254`) is "a clearer, better-specified prompt". The evaluator criteria (`evaluator.py:18-29`) score clarity, context completeness, output definition and conciseness, but nothing measures result quality, enrichment or meta-leakage | Code |

## 3. Root causes

1. **The compiler is framed as a prompt editor, not a result upgrader.** Its role, its rules and its rubric reward
   specification: sections, output definitions, constraints. Nothing rewards the domain detail that improves the
   final result. (`architect.py:202-222`, `:254`, `evaluator.py:18-29`)
2. **Format is fixed by mode, not chosen by the request.** Quick is wired to the professional style, so sections
   are the default everywhere. (`pipeline.py:49`, `architect.py:107-114`, `local.py:176-212`, core skills)
3. **Skills are written as instructions for a prompt writer and copied verbatim.** For example "Ask for…",
   "Produce a … prompt", "Add an Approach section". They should be expertise the compiler applies. The local
   engine copies them, and the AI compiler often does too. (`architect.py:224-235` `_skill_block`, `local.py:160-172`)
4. **The intent model has no notion of modality or target capability.** The deliverable labels ("image
   prompt", "video script") are prompt-writing artifacts. The platform list knows only chat assistants and one
   `creates_images` flag. (`intent.py:311-325`, `adapters.py`, `schemas.py:7`)
5. **Validation does not separate facts from recommendations.** It catches invented numbers well, but it also
   blocks the enrichment the product needs. Its repair hints push the prompt back towards questions.
   (`validation.py:433-446`, `:722-737`)
6. **Policy text written for the compiler leaks into the output.** The contract explains what the prompt must not
   do, and weaker models copy those negations into the prompt. (`architect.py:163-200`)

## 4. What to keep

Keep all of the following unchanged unless noted:
- API contracts: `OptimizeRequest`/`OptimizeResponse`. New platform ids are additive.
- Auth, devices and pairing, history, the dashboard, the website and the Chrome extension.
- The model router: pools, breakers, last-resort margin, metrics.
- The pipeline shape: analyze → route → compile → validate → one bounded repair → Deep review/refine.
- Deadlines and the paid-fallback guard.
- Primary-action classification (`intent.classify_action`) and blocking-input detection (`blocking_inputs`). Keep
  the ask-first-only-when-blocked policy itself, and change only how it is worded in prompts.
- Validator checks for user facts: entities and gazetteer, user numbers, currency and units, negated
  constraints, language, the intent-downgrade check and question splitting.
- The skill registry format, the deterministic router and pin/disable.
- Honest labelling: local results say "local", and warnings stay.
- Multilingual support, including Arabic and Darija. Existing tests keep passing, but no new Darija work for
  now.

## 5. Proposed changes

### 5.1 Compiler (`architect.py`, `pipeline.py`)
- **New role and contract.** "You upgrade the user's request into the final instruction the target executes. Same
  idea, same subject, same action and deliverable, same facts and constraints, enriched with the professional
  detail an expert would add. The result is the instruction itself: no commentary, no notes to the assistant
  about how you wrote it."
- **Format policy, chosen deterministically** before the call (new `format_policy(analysis, modality, target)`):
  - `prose`: image, video, motion, audio, short copy, explanation. One or a few paragraphs, no headings.
  - `prose+deliverable`: copy and content. A short paragraph plus one line that names the exact deliverable.
  - `structured`: multi-part software builds, research briefs, plans. Headings only for parts that change the
    output (requirements, constraints, acceptance), never "Objective" or "Context" as boilerplate.
  - `target_syntax`: a target with its own documented syntax (see 5.3).
- **Fix the Quick wiring.** Quick uses its own guidance and core set: intent-analysis only, plus at most 2
  domain skills. Deep gets more expertise, not more sections.
- **Resolve defaults inside the prompt.** Under the proceed policy the compiler picks the default itself and
  writes it as part of the instruction ("in a warm, confident tone"). It never writes "if X isn't specified,
  choose…" or "state your assumptions".
- **Contract wording becomes positive.** The compiler is told what to produce. A short "never write these into
  the prompt" list covers meta phrases such as "without a plan", "without questions", "state assumptions" and
  "as an AI".
- **Prompt-about-a-prompt guard.** The compiler may ask the target to write a prompt only when the user asked
  for a prompt ("write me a Midjourney prompt for…"). Detected in `intent.py`.
- **Limitation handling.** When the target cannot produce the modality, the prompt still asks for the user's
  deliverable, and the response carries a `warnings` entry. Example: "Claude can't generate images. This
  prompt is ready for an image tool. Pick Nano Banana, Midjourney or ChatGPT as the target to adapt it." This
  is a UI message, not text in the prompt. A `capability_note` field can be added later. In this phase it
  stays in `warnings`, so no contract change.
- **Evaluator rubric (Deep).**
  - Replace `context_completeness` and `output_definition` with `result_quality` (would this prompt produce a
    better result?), `expert_enrichment` and `no_meta`.
  - Keep `intent_preservation`, `constraint_compliance` and `model_compatibility`.
  - `unsupported_assumptions` now means invented facts, not recommendations.

### 5.2 Skills (`skills/`)
- **Rewrite skill bodies as expertise, not instructions.**
  - Keep `Domain knowledge` and `Constraints`.
  - Replace `Instructions` with an **`Enrichment`** section: the dimensions an expert fills in when the user left
    them open, with sensible defaults per context.
  - Add a **`Never`** section covering what the skill must not add.
  - `skills.py` reads the old sections too, so the migration can happen one skill at a time.
- **Core consolidation (19 to 18 skills, fewer always on).**
  - Merge `core.clarification` into `core.intent-analysis`: one policy, ask only when blocked.
  - `core.constraint-engineering` keeps "preserve user constraints" and drops "Ask".
  - `core.context-engineering` drops "turn the rest into questions".
  - `core.prompt-architecture` becomes the format-policy guidance and drops "prefer concrete numbers" and the fixed
    section order.
  - `core.task-decomposition` is no longer always on in Deep. It is keyword-routed, for plans and multi-phase
    builds only, with no invented step counts.
  - `core.output-formatting` stays light.
- **Domain skills.** Remove the invented counts ("3 to 5 headlines", "2 or 3 options", "3 to 6 steps"). Rephrase
  "Ask for X" as the expertise itself.
- **Routing fixes, general rather than per case.**
  - Plural/singular normalisation in `contains()`.
  - French and Arabic keywords for architecture, market, audience and image ("affiche", "planning", "subject
    line").
  - Drop over-broad keywords ("ad" from creative-direction, bare "fix" from debugging when the object is text).

### 5.3 Targets and adapters (`adapters.py`, `schemas.py`, `packages/shared/src/engine.ts`, dashboard studio list)
- **Separate the three ideas.** A *target* is what the user picks: a platform such as ChatGPT, or a tool such
  as Midjourney. Its *output modalities* are what it can hand back natively (text, code, image, video, audio).
  Its *prompt syntax* is natural language or documented parameters.
- A `TargetProfile` adds:
  - `kind` (assistant | image | video | audio);
  - `modalities`;
  - `syntax`;
  - `supports_negative_prompt`;
  - `image_to_video`;
  - `notes`;
  - a **`source` URL and `verified_on` date for every capability field**.
  - Unknown stays `None`, and UNI makes no claim.
- **New target ids** (additive `PlatformId` values): `nano_banana`, `midjourney`, `higgsfield`, `kling`, `veo`,
  `seedance`, `elevenlabs`. The existing ones are `chatgpt`, `claude`, `gemini`, `perplexity` and `grok`.
  - The extension keeps detecting chatgpt.com and claude.ai only.
  - New targets are picked in the dashboard Studio. Later they could also be picked in the extension's target
    menu.
- **Capability verification happens before any adapter code**, against each vendor's official docs. Nothing in
  this proposal asserts a specific parameter or limit as fact. For example, whether a given Midjourney version
  accepts a given parameter, or how ElevenLabs expresses delivery in a given model, is recorded only after
  checking the docs.

### 5.4 Validator (`validation.py`)
Three tiers, decided from context rather than a whitelist:

| Tier | What | Examples | Result |
|---|---|---|---|
| User facts and hard constraints | Entities, numbers, units, currencies and negated constraints the user wrote; the user's duration, ratio, length or count | "10 secondes", "9:16", "14,500 MAD", "without new libraries" | Must be kept (**hard**, unchanged) |
| Expert recommendations | A number tied to a **technical parameter dimension**, where the user left that dimension open | lens "85mm", "24 fps", "16:9", "1080p", "768px breakpoint", "ease-out 300 ms", "Python 3.12" when no version was given | Allowed. Shown in the UI as "UNI suggested". **Hard** only if it conflicts with a value the user gave for the same dimension (user said 10 s, prompt says 8 s → `constraint_changed`) |
| Unsupported factual claims | Numbers or claims asserted about the world or the user's business | price, percentage results, statistics, customer counts, founding year, awards, ingredients, "#1" | **Hard** `claim_invented` (repair: remove it, never "ask for it") |

Implementation:
- A small dimension table: duration, aspect ratio, resolution, frame rate, focal length, px, ms, version,
  word or item count.
- Claim cues: currency, %, "customers/clients/users", years after "since/depuis", "award/prix", "studies show".
- A number matching neither stays **soft**.
- Numeric validation is not disabled.

New checks:
- `prompt_about_prompt` (hard): the target is asked to write a prompt when the user didn't ask for one.
- `meta_leakage` (soft, repair in Deep): compiler-policy phrases inside the prompt.
- `section_overuse` (soft): headings in a prose-format request.

Repair hints are rewritten so no hint suggests asking the user, unless input is blocked.

### 5.5 Local fallback (`local.py`)
- Same philosophy, deterministic.
  - Prose format for media and copy: the user's sentence plus enrichment clauses taken from the routed skills'
    `Enrichment` defaults. Those clauses only add dimensions the user left open, and are written in English and
    French (other languages keep today's behaviour).
  - Structured only for software builds.
- Never copy skill instructions or core-skill constraints.
- No "I haven't specified" block when nothing is blocked.
- Fix the missing-context hints so stated details are not listed as missing.
- The result is still labelled local, with a warning.

## 6. Creative intelligence

Rather than many new skills, there are 3 new ones and 2 extended ones. Each skill is one domain with its own
vocabulary and failure modes:

| Skill | Status | Covers |
|---|---|---|
| `creative.image-generation` | **Extend** | Art direction, photography (lens look, depth of field, angle), composition and visual hierarchy, lighting (key, rim, volumetric, time of day), materials and textures (glass refraction, brushed metal, fabric), palette, product and advertising photography (hero product, negative space for copy, brand codes), style versus medium, text-in-image caution. Deliverable: **the image**. A prompt for it is written only when asked |
| `creative.creative-direction` | **Keep, sharpen** | Campaign concept and visual language across formats. Not used for a single image request unless the user asks for a direction |
| `creative.video-generation` | **New** | Cinematography (shot size, lens, framing), camera movement (dolly, orbit, crane, handheld, locked-off), subject movement and motion physics (weight, inertia, fluids), temporal consistency (identity, wardrobe, lighting continuity), pacing within the clip, transitions, image-to-video (what to animate, what must stay fixed), duration and ratio kept from the user |
| `creative.motion-design` | **New** | The 12 animation principles as they apply to UI and brand motion, timing and spacing, easing (named curves, overshoot), typography animation (kinetic type, reveal and tracking), visual rhythm and beat sync, parallax layering, compositing (depth passes, blend modes), After Effects expressions and procedural animation (wiggle, loopOut, valueAtTime: code delivered when the target is a text assistant), Lottie/CSS output when the target is code |
| `creative.audio-voice` | **New** | Voice direction (persona, age, accent kept from the user), emotion and delivery (warmth, energy, intent per line), pacing and pauses, pronunciation of names, sound design and atmosphere (layers, room tone), sync to picture (timecodes, hit points). Expressed in the form the chosen audio tool documents |
| `marketing.*`, `development.*`, `research.*`, `business.*` | **Keep, clean** | Remove invented counts and "Ask for" phrasing; add `Enrichment` defaults |

## 7. Before and after examples

**Before** is a real output from run 2 where available (marked *measured*). **After** is *illustrative*: hand
written to show the target behaviour, not engine output and not a template.

**Image, EN, ChatGPT**
- Original: "Generate a 16:9 image of a lighthouse on a cliff during a storm, oil painting style."
- Before (*measured*, local fallback): sections; "Produce a single descriptive image prompt…"; "Deliver: image
  prompt"; "I haven't specified: subject; style or medium; aspect ratio…".
- After (*illustrative*): "Generate a 16:9 oil painting of a lone lighthouse on a jagged sea cliff in a violent
  storm. Thick impasto brushwork, churning slate-grey waves breaking white against the rocks, rain driven
  diagonally by the wind, the lighthouse beam cutting a warm gold shaft through the dark. Low camera angle from
  the shoreline so the cliff and tower dominate the upper third, deep blue-grey and storm-green palette with
  the beam as the single warm accent. Create the image itself."

**Image, FR, Midjourney** (syntax to be verified against the Midjourney docs before shipping)
- Original: « Crée une affiche illustrée pour un concert de jazz à Essaouira, style rétro années 60. »
- After (*illustrative*): a descriptive line in French or English, as the docs advise. "Affiche illustrée de
  concert de jazz à Essaouira, style rétro années 60, saxophoniste en silhouette devant les remparts au
  coucher du soleil, aplats sérigraphiés, palette orange brûlé, bleu atlantique et crème, grain d'impression,
  composition verticale avec espace réservé en haut pour le titre", followed only by parameters the docs
  confirm (aspect ratio, for example).

**Video, FR, Veo** (Measured before: Deep `p-fr-video` was "Crée une vidéo… Fournis la vidéo prête à être
utilisée, sans plan, sans étapes et sans questions.")
- After (*illustrative*): « Vidéo verticale 9:16 de 10 secondes, au ralenti : un verre de thé à la menthe
  posé sur un plateau en laiton ciselé, le thé versé de haut en un long filet ambré qui forme une mousse
  légère. Plan serré à hauteur du verre, objectif macro, lumière chaude de fin d'après-midi en contre-jour
  qui fait briller le thé et la vapeur. Caméra fixe avec un très léger travelling avant ; le filet reste
  continu, la mousse monte de façon réaliste, les feuilles de menthe restent en place. Arrière-plan flou d'un
  salon marocain. »

**Motion design, EN, Claude**
- Original: "Animate my logo reveal for a 5-second intro."
- After (*illustrative*): "Create a 5-second logo reveal as an After Effects-ready animation plan with working
  expressions: the mark scales from 92% to 100% with a fade-in (ease-out cubic), settles with a slight
  overshoot at 1.2 s, the wordmark tracks in from +80 to 0 letter-spacing between 1.4 and 2.4 s, a soft
  light sweep crosses at 3 s, hold to 5 s. Give the layer structure, keyframe timings and the expressions for
  the overshoot and the sweep." Claude can't render video, so the warning says so and offers a video target.
  The deliverable stays an animation the user can build, not a "brief".

**Audio, EN, ElevenLabs** (delivery syntax to be verified against the ElevenLabs docs)
- Original: "Voiceover for my perfume ad: 'Night falls. You stay.'"
- After (*illustrative*): the user's two lines unchanged, with direction in the form the selected ElevenLabs
  workflow documents. For example: intimate, low, unhurried female voice; a breath before "You stay."; a long
  pause between the lines. No invented script lines.

**Coding, EN, Claude** (Measured before: Quick `p-en-front` was already good, natural and direct.)
- After (*illustrative*, keeps it): "Build a React + TypeScript date-range picker that shows two months side by
  side and is fully keyboard operable (arrow keys move by day, PageUp/PageDown by month, Enter selects start
  and end, Escape cancels) with ARIA grid semantics and visible focus. Handle disabled dates, min/max range
  and an empty selection. No date-picker libraries. Give the complete component, its types and a short usage
  example in an artifact." The structure stays light; the value is in the expertise.

**Marketing, FR, Claude** (Measured before: Deep `p-fr-copy` used five XML sections plus a meta line about tone.)
- After (*illustrative*): « Rédige le texte d'une publicité LinkedIn pour Velo Rif, un service de vélos
  électriques pour entreprises. Cible : responsables RH et dirigeants de PME. Ouvre sur une accroche qui tient
  dans les ~125 premiers caractères (avant le « voir plus »), mets en avant un bénéfice concret pour
  l'entreprise (trajets des équipes, image RSE), ton professionnel et chaleureux, un seul appel à l'action.
  Aucun chiffre ni témoignage inventé. » The 125-character limit is a channel recommendation, not a user
  fact. It is allowed under the new validator tiers.

## 8. Roadmap

Each phase ends with build, typecheck and tests green, plus a bounded measurement. Nothing in a phase ships
without your review. Estimates are focused working sessions, not calendar promises.

| Phase | Work | Size |
|---|---|---|
| 0 | Verify capabilities in official docs for the 12 targets; write `targets.json` with a source URL and date per field. Unknown stays `None` | 0.5–1 day |
| 1 | Validator tiers (facts, recommendations, claims), dimension conflicts, `prompt_about_prompt`, `meta_leakage`, `section_overuse`, repair hints. Tests first | 1.5–2 days |
| 2 | Intent: modality detection, fix the deliverable labels ("image prompt", "video script", first-match), prompt-writing detection. Compiler: role, format policy, the Quick wiring fix, inline defaults, positive contract, limitation warnings. Evaluator rubric | 2–3 days |
| 3 | Skills: core consolidation, `Enrichment`/`Never` sections, image-generation extension, 3 new creative skills, routing fixes (plurals, FR/AR keywords, over-broad keywords) | 2–3 days |
| 4 | Targets: `TargetProfile`, additive `PlatformId` values, `packages/shared/src/engine.ts`, the dashboard Studio list (no UI redesign). The extension stays on chatgpt/claude detection | 1–2 days |
| 5 | Local fallback rewrite to the same philosophy (EN/FR enrichment clauses) | 1–1.5 days |
| 6 | Regression suite, then the A/B harness, then one bounded A/B run, then a report | 2 days + run time |

## 9. Tests and A/B evaluation

**Regression tests (deterministic, no network):**
- Format policy per modality and target: an image request has no headings; a multi-part build is structured.
- Never `image prompt` or `video script` unless the user asked for a prompt or script, in EN and FR.
- Validator tiers:
  - "85mm", "24 fps", "16:9" pass when open;
  - "8 seconds" fails when the user said 10;
  - an invented price, % or customer count fails;
  - existing fact checks unchanged.
- No meta phrases ("sans plan", "state your assumptions") in compiled or local output.
- Limitation path: Claude plus an image request gives the same deliverable plus a warning.
- Parity in Quick, Deep and Auto with a fake provider, including the local engine.
- The existing 517 API tests still pass. Tests that assert local section headers are updated deliberately and
  listed in the PR.

**A/B evaluation of actual outputs:**
- **Cases:** 40, written before implementation and frozen. EN and FR, half each.
  - Image: 10.
  - Video: 6.
  - Motion design: 6.
  - Marketing: 10.
  - Coding: 8.
- **Arms:** A is the original prompt sent to the target; B is the UNI prompt sent to the same target, model and
  settings. Same seed where the API offers one.
- **Text and code outputs (automated):**
  - The target is an NVIDIA-hosted text model, standing in for ChatGPT and Claude, which UNI must not call
    from your accounts. This limit is stated in the report.
  - Coding cases ship hidden unit tests, so pass rate is objective.
  - Marketing outputs are judged blind and pairwise (A/B order randomised) by a judge outside the engine's
    registry, on the same 8 criteria you listed. Each pair is judged twice with the order swapped, and
    disagreements are counted as ties.
- **Image, video and audio outputs (manual by default):**
  - No free generation API for these is configured, and paid generation is off.
  - The harness produces a scoring sheet with randomised A/B labels. You generate both in the real tool
    (Nano Banana, Midjourney, Veo, Kling…) and score them.
  - If an official free endpoint for an image model turns out to be available, it can be added after you
    approve it.
- **Metrics:**
  - win/tie/loss per criterion;
  - intent preservation;
  - attempts needed to reach an acceptable result (manual arm);
  - prompt latency and tokens.
- **Run safety, built in from the start:**
  - a hard 60 s timeout per call;
  - concurrency 2;
  - one JSONL checkpoint line per completed item, with `--resume`;
  - a total wall-clock budget (for example 20 minutes) and a call budget;
  - abort after 5 consecutive provider errors;
  - a progress line per item;
  - a dry-run mode;
  - no retries beyond one.

## 10. Risks, trade-offs, latency, dependencies

**Risks:**
- **Over-enrichment.** Rich prompts can over-constrain creative freedom. Mitigations: an enrichment budget per
  modality (fill open dimensions only); "Never" lists; the evaluator's `unnecessary constraints` criterion.
- **Weak compilers.** Bolt and Lightning may produce generic adjectives instead of real expertise. Mitigation:
  concrete skill palettes and a measured A/B. If Quick quality on Bolt stays low, Quick creative requests may
  need Lightning.
- **Capability drift.** Vendors change syntax and features. Mitigation: a source and date per field, and unknown
  means no claim.
- **Validator tolerance.** Tiers that let recommendations through could also let a fact slip through. Mitigation:
  claim cues stay hard, and conflicts with user values stay hard.
- **Test churn.** Tests built around section output will change. Each change is listed, not silently rewritten.
- **NVIDIA reliability.** It was measured today: Quick fell back on 63 of 64 rows during a slowdown. That is
  independent of this proposal. A separate decision is whether Quick's breaker cooldown or budget should change.

**Latency** (*estimates*, to be measured):
- Measured today: Quick p50 4.1–5.0 s; Deep p50 18.6–22.7 s.
- Prose prompts are often shorter than sectioned ones, so output tokens may fall for media requests, while
  richer enrichment adds tokens.
- Expected Quick change: within ±15%.
- Fewer always-on core skills cut input tokens: Quick averaged about 2,500, and dropping 3 core skill blocks
  saves roughly 400–600.
- Deep keeps 2–3 calls.

**Dependencies:**
- access to official docs for phase 0;
- NVIDIA availability for the A/B run;
- your manual generation for the image, video and audio arms;
- your decisions below.

**Decisions needed from you:**
1. Which targets are in v1: all 12 listed, or a first set (ChatGPT, Claude, Gemini, Nano Banana, Midjourney, Veo,
   ElevenLabs)?
2. Should a limitation note appear only as a UI warning, which is the proposal, or also as one line inside the
   prompt?
3. Is a Darija freeze acceptable: existing behaviour and tests kept, no new Darija work?
4. Is manual scoring acceptable for the image, video and audio A/B arms?
