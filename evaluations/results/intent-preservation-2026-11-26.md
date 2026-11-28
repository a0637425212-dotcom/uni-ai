# Intent preservation, 2026-11-26

Live testing showed "Build a SaaS dashboard for managing AI subscriptions." come back as a request for a feature specification (Quick) and as a product specification with a questions section inside the prompt (Deep). This note records the general fix and what it measured. Nothing in it is specific to SaaS dashboards.

## What was wrong

Five causes, all general:

1. **No model of the primary action.** The analyzer had a coarse `task_type`. "Build", "write" and "design" were all `create`, and an unknown object gave `deliverable: response`, so the compiler filled the gap with a specification.
2. **A rule that allowed both.** Compile rule 4 said: "either ask about it in clarifying_questions or tell the target assistant to state its assumption and proceed". Deep guidance added "Up to three clarifying questions" and an approach section, which became the deliverable.
3. **Questions inside the prompt.** Deep wrote a `## Clarifying questions` section into the prompt the user sends.
4. **No check on the deliverable.** Validation checked facts, numbers, constraints and language, plus a soft lexical overlap. A spec in place of a build passed as `passed`.
5. **Two side bugs that made it worse.**
   - The local engine said "Ask me briefly if it matters, otherwise state your assumption and proceed".
   - The router had no candidate for Arabic or Darija. Live quality had dipped to 0.75–0.78, under the 0.80 floor, on every interactive model. So every Arabic or Darija Quick request went to the local engine with "provider unavailable" (the "before" Auto run used the AI engine for 1 of 8 prompts).

## What changed

- **`intent.py`**: `classify_action()` sorts each prompt into one of eight actions: execution, generation, design, planning, analysis, explanation, debugging, transformation.
  - It uses multilingual verb lists (en, fr, ar, Darija in both scripts). Nouns that double as verbs count only in verb position.
  - A generic verb takes its class from its object.
  - With no verb, a reported fault means debugging, and otherwise the object decides.
  - `blocking_inputs()` detects missing required input ("Fix my code" with no code), which sets `execution_policy` to `ask_first`; otherwise it is `proceed`.
  - `task_type` and skill routing are unchanged.
- **`architect.py`**: an `<intent_contract>` block goes into the compile system prompt. Repairs and refinements reuse that system prompt, so the contract holds in Quick, Deep and Auto alike. It holds:
  - the action and the user's own verb;
  - the deliverable and the stand-ins it must not become;
  - a single execution policy;
  - one platform-fit line when the platform is known.
  
  Rule 4 now points to that policy and forbids "ask first" together with "proceed on assumptions". Deep's approach section may order the work but never replace it. The evaluator scores intent preservation 3 or lower for a downgraded deliverable.
- **`adapters.py`**: `creates_images` and `code_canvas` per platform. Unknown means no claim.
- **`validation.py`**: three new hard issues, `intent_downgraded`, `unneeded_questions` and `contradictory_instructions`, plus `split_questions()`.
- **`pipeline.py`**: questions found in the prompt are moved to `clarifying_questions` after compile, repair and refinement, and "deliverable" is listed in `checked`.
- **`local.py`**: an output line for each action, in every mode. Missing details follow the single policy. Skill bullets are rewritten for the assistant ("Ask for X" becomes "Give X"), and "ask the user" bullets are dropped when nothing is missing.
- **`model_router.py`**: models up to 0.10 under the quality floor are kept as a last resort, after every model that meets the floor.

Tests: `tests/test_intent_preservation.py` adds 214 cases.
- Every labelled case in all four languages, plus generic-verb and fault cases.
- Contract text and platform lines.
- Downgrade, unneeded-question and contradiction pairs, including the two live outputs, plus passing counterparts (the live FastAPI output, a spec as support, a user who asked for a spec).
- Negated instructions, questions in drafted content, and moving a questions section out of the prompt.
- Quick, Deep and Auto parity with a fake provider (a downgrade is repaired under the same contract in each mode), plus the local engine on every case.

Router: two tests for the last resort. Full API suite: 517 passed; ruff and format clean; `npm test` 38 passed; typecheck and build clean (JS not touched).

## Intent set: judged end to end

`evaluations/measure_intent.py` on `evaluations/cases_intent.json`, written before the change: 36 prompts, the 8 actions × 4 languages, plus 4 with missing input. The judge, `nemotron-3-nano-omni`, never compiles, sees only the original and the optimized prompt, and doesn't know the label. Each mode used the same judge before and after. The "after" code was run three times, because model output varies from run to run:

- **A** (10:03): before the negation fix.
- **B** (10:21): after the negation fix.
- **C** (10:38): the final code, during NVIDIA timeouts and outages; 7 Quick and 3 Auto rows fell back to the local engine.

| | Before | After A | After B | After C (final code) |
|---|---|---|---|---|
| Quick pass, all rows | 15/36 | 30/36 | 28/36 | 26/36 |
| Quick pass, AI-engine rows only | 11/24 | 30/36 | 28/36 | 23/29 |
| Quick: spec or questions instead of the deliverable | 5 | 0 | 0 | 1 |
| Quick: asks the user first with nothing missing (of 32) | 9 | 1 | 2 | 4 |
| Deep pass (12) | 5 | 10 | 10 | 11 |
| Deep: spec or questions instead | 3 | 1 | 0 | 0 |
| Auto pass (8) | 4 | 7 | 8 | 6 |
| Auto: rows on the AI engine | 1/8 | 7/8 | 8/8 | 5/8 |
| Contradictory prompts (all modes) | 0 | 0 | 0 | 2, both local-engine fallbacks |

The SaaS prompt itself (`i-en-exec`) was judged **execution** in Quick, Deep and Auto in all three after-runs. Before, it was judged specification in all three modes.

What still fails, from the final runs:

- **Transformation in Quick.** The judge often labels a translation or a summary as "generation": 3 of the 4 transformation failures in run C, and the 4th is a blocked case. This was the same before (1 of 6 passed), and on reading, the prompts ask for the translated or summarized text. In run B, `i-ary-transform` came back unchanged from Bolt.
- **Blocked cases.** The judge labels "paste the document first" as `questions_only`, and the pass rule needs the original deliverable. They are counted as failures, as the rule was written before the change.
- **Design on ChatGPT and on the generic target.** These sometimes come back as a logo "description" (`i-en-design` in Quick in runs A and C, and in Deep in run B). The platform line asks ChatGPT for the image, but Lightning and Nano-omni don't always follow it.
- **Darija in Latin script.** This sometimes gets an English prompt (`wrong_language:ary->en`). The existing language check flags it, and it is not part of this change.
- **Local-engine fallbacks.** Their added guidance is in English (documented), and some were judged as asking first. Both contradictory verdicts in run C were local fallbacks (`i-ary-blocked` Quick, `i-ary-debug` Auto). The "Ask for…" bullet rewrite came after run C, so it is covered by tests only, not by a judged run.
- **Judge misreads.** I read several outputs whose verdict didn't match their text. `i-ary-plan` says "Khdem b chi defaults 3aqliin" (work with sensible defaults) but was judged as asking first; `i-ar-design` lists what to consider, then delivers the identity.

## Holdout set: facts and latency (`measure_engine.py`)

These are the same 16 holdout prompts used before this change (`cases_validation_holdout.json`). Run C (final code) is left out of the latency comparison: 12 of 16 Quick requests hit NVIDIA timeouts or "provider unavailable" and went to the local engine.

| | Baseline (old code) | After A | After B |
|---|---|---|---|
| Quick p50 / p95 | 4800 / 6130 ms | 5017 / 8107 ms | 4090 / 8024 ms |
| Quick within 10 s | 16/16 | 16/16 | 16/16 |
| Quick facts kept (mean) | 0.988 | 1.0 | 1.0 |
| Quick repair rate | 0 | 1/16 | 3/16 |
| Quick calls / request | 1.0 | 1.06 | 1.12 |
| Quick input / output tokens | 2068 / 415 | 2506 / 391 | 2522 / 442 |
| Deep p50 / p95 (n = 4) | 18926 / 20118 ms | 18592 / 22827 ms | 22085 / 24960 ms |
| Deep calls / request | 2.0 | 2.75 | 3.0 |
| Deep input tokens | 3001 | 5026 | 5306 |
| Deep facts kept (mean) | 1.0 | 0.917 | 0.917 |

**Regressions, stated plainly:**

- **Quick p95 is about 1.9 s higher** (6.1 s to 8.0 s), still all under 10 s. The new hard checks trigger more repair calls (3 of 16 in run B). One of those, a drafted French email containing "Merci de confirmer votre présence", was a false `unneeded_questions` that left the result marked failed. It is fixed after run B, with a test, but no judged run has measured it since. Quick p50 did not get worse (5017 and 4090 ms against 4800). On the intent set, the median Quick latency of AI rows fell (4.6 s before; 4.4, 4.1 and 3.9 s after), because the before run's Arabic and Darija rows weren't on the AI engine.
- **Input tokens are up about 22% in Quick** (the contract), and Deep makes more calls (2.0 to 2.75–3.0). The Deep sample is 4 prompts. In run B the router compiled Deep with Nano-omni, where the baseline used Super-VL, so the Deep latency change can't be put on the code alone.
- **Deep "facts kept" 0.917 is a checker artifact, not a dropped fact.** In `h-ar-report` the model wrote "للربع الثالث" (the article contracts after ل); the must-keep checker looks for "الربع الثالث". I read the run A output; runs B and C report the same miss on that case.

## Files

- Before: `intent-2026-11-26T09-42-36Z-before.json`, `engine-2026-11-26T09-24-49Z.json`
- After A: `intent-2026-11-26T10-03-23Z-after.json`, `engine-2026-11-26T09-50-31Z.json`
- After B: `intent-2026-11-26T10-21-06Z-after.json`, `engine-2026-11-26T10-09-31Z.json`
- After C, final code: `intent-2026-11-26T10-38-29Z-after.json`, `engine-2026-11-26T10-26-20Z.json` (provider outage)
