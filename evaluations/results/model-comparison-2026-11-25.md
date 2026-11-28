# Model comparison · 2026-11-25

Source: `benchmark-2026-11-25T13-24-08Z.json` (raw rows), `benchmark-2026-11-25T13-24-08Z-report.json` (computed by `evaluations/analyze_benchmark.py`).

**Setup.** NVIDIA hosted trial API (`integrate.api.nvidia.com`). Each model used its settings from `apps/api/app/engine/models.json`, with thinking off. Calls had a 30 s timeout and no retries. The 16 cases are 4 each in English, French, Arabic and Moroccan Darija (Arabic and Latin script). Each case used professional mode: one compile call plus one evaluation call, no refinement. Free calls only; no paid provider.

**How far to trust it.** 16 cases per model, 4 per language: differences of a few points are within noise. All cases were classified low or medium complexity; **no high-complexity case was measured**. Hosted-trial latency depends on shared load, so a single run is a snapshot.

## 1. Summary

| | Bolt e4b | Lightning 30b | Super-VL 120b | Nano-omni 30b | Ultra 550b |
|---|---|---|---|---|---|
| **Quality composite** (0-100) | **91.2** | 79.6 | **91.2** | 86.1 | 69.9 |
| Model self-score /10 | 9.59 | 7.22 | 8.96 | 7.38 | 9.18 |
| Skill precision / recall | 0.88 / 0.53 | 0.63 / 0.31 | **0.94** / 0.50 | 0.81 / 0.41 | 0.88 / 0.72 |
| Facts kept (intent preservation) | 94.8% | 93.8% | **100%** | 97.9% | 100%¹ |
| Output in the user's language | **100%** | 81% | **100%** | 94% | 38% |
| Cases with invented numbers | **0** | 2 | **0** | 1 | 1 |
| JSON valid: compile / evaluate | 100% / 100% | 100% / 100% | 100% / 100% | 100% / 100% | **31%** / 100% |
| Timeout rate / local fallback | 0% / 0% | 0% / 0% | 0% / 0% | 0% / 0% | **69% / 69%** |
| **Compile call** mean / p50 / p95 | 5.1 / 5.0 / 7.7 s | **3.7 / 3.3** / 7.5 s | 10.0 / 8.2 / 21.2 s | 5.9 / 5.9 / 7.5 s | 21.5 / 23.7 / 25.8 s |
| **Evaluate call** mean / p50 / p95 | 4.8 / 4.8 / 6.1 s | 4.5 / 4.1 / 6.7 s | 5.9 / 4.3 / 15.6 s | 6.2 / 5.9 / 10.1 s | 13.6 / 13.8 / 18.8 s |
| **Full optimization** (both calls) mean / p50 / p95 | 10.0 / 9.9 / 13.8 s | 8.2 / 7.9 / 11.7 s | 15.8 / 14.2 / 24.9 s | 12.1 / 12.1 / 14.2 s | 38.4 / 35.0 / 55.8 s² |
| Compile ≤ 2 s / ≤ 5 s / ≤ 10 s | 0 / 50 / 100% | 0 / **88** / 100% | 0 / 0 / 69% | 0 / 25 / 100% | 0 / 0 / 0% |
| Tokens per case, in / out (2 calls) | 2842 / 780 | 2857 / 1157 | 2967 / 1123 | 2864 / 1206 | 2916 / 1119 |

¹ Over all cases; the local fallback keeps facts verbatim. ² The 5 cases that returned.

Not benchmarked (excluded in the registry, probed during this run):
- Kimi `moonshotai/kimi-k3.1-pro`: timed out after 45 s again.
- GLM `z-ai/glm-5.3-flash`: timed out after 45 s.
- MiniMax `minimaxai/minimax-m3.1-flash`: answered a tiny probe in 13.4 s; one compile call took 59 s earlier.
- Gemma `google/gemma-3-12b-it`: listed in the catalog, but returns 404 on chat.

No DeepSeek, Qwen or Llama chat model is on this endpoint.

## 2. By language (composite · facts kept · output language · skill recall)

| | en | fr | ar | ary (Darija) |
|---|---|---|---|---|
| Bolt | 94.8 · 100% · 100% · 0.63 | **96.0** · 100% · 100% · 0.75 | 89.7 · 100% · 100% · 0.38 | 84.3 · **79%** · 100% · 0.38 |
| Lightning | 89.8 · 100% · 100% · 0.50 | 84.0 · 100% · 100% · 0.25 | 75.3 · 88% · **75%** · 0.25 | 69.2 · 88% · **50%** · 0.25 |
| Super-VL | 92.2 · 100% · 100% · 0.50 | 94.1 · 100% · 100% · 0.63 | **89.9** · 100% · 100% · 0.50 | **88.6** · 100% · 100% · 0.38 |
| Nano-omni | 87.8 · 92% · 100% · 0.50 | 88.6 · 100% · 100% · 0.38 | 85.8 · 100% · 100% · 0.38 | 82.2 · 100% · 75% · 0.38 |
| Ultra | 86.0 | 77.3 | 56.4 | 60.0 (mostly local fallback) |

The fastest model is not the best one. Lightning wins on speed, but in Arabic and Darija it answered in the wrong language 25-50% of the time, and invented numbers twice. Bolt's weak spot is Darija in Latin script: it dropped "Fes" from one prompt and "console" from another.

Skill recall is low for every model (0.31-0.72). The model can only narrow the router's candidates, and the router itself offers 75% of the expected skills. Most of the gap is the router's gaps, already listed in TASKS.md, not the model's.

## 3. Categories

**Interactive** (real-time extension optimization)
- **Bolt.** Best composite with Super, perfect JSON, no invented numbers, right language every time. One compile call is p50 5.0 s, p95 7.7 s, 100% under 10 s.
- **Lightning.** Fast fallback, and for English and French only. In those two languages it holds 84-90; in Arabic and Darija it fails on language too often.

**Advanced** (complex requests, user accepts a longer wait)
- **Super-VL.** Highest quality, and the best for Arabic and Darija: 100% facts and right language everywhere. Its compile p95 of 21 s is far over the interactive limit.
- **Nano-omni.** Solid all-round (86.1). It's 25% under 5 s, so it is a secondary advanced model.

**Excluded**
- **Ultra:** 69% timeouts at 30 s.
- **Kimi** and **GLM-flash:** no answer within 45 s.
- **MiniMax-flash:** 13-59 s.
- **Gemma-3-12b:** 404.

None of these come back without a new benchmark.

**Latency targets.** No model reached the 2 s ideal for a full compile call on the hosted trial API. The fastest p50 was 3.3 s. Only a single-call path meets "acceptable under 5 s", and Bolt meets it only half the time. Getting to under 2 s would need self-hosted inference, shorter outputs, or streaming the prompt to the UI as it is written. That is a follow-up decision, not something this run can show.

## 4. Can the evaluation call be replaced by deterministic validation?

The same 68 AI-written prompts were scored two ways: by the model's evaluation call, and by UNI's rule-based checks. Both scores were then compared to the objective results: facts kept, right language, no invented numbers.

| | Model evaluation call | Deterministic checks |
|---|---|---|
| Correlation with the objective results | 0.13 | 0.22 |
| Objective failures caught (of 11) | 3 (score < 7) | 5 today (4 invented-number, 1 language) |
| Mean score given to failed prompts | 7.9 / 10 | n/a |
| Cost per optimization | +4.1 to 5.9 s (p50), about 40% of the tokens | ~0 ms, no tokens |

The evaluation call adds about 5 s and roughly doubles the token cost, yet catches little. Models grade themselves high: Bolt gave itself 9.6 on average, including 9.9 on a prompt that lost the city name.

Two gaps explain all six failures that today's deterministic checks miss. Each closes with one addition to the checks:
1. **Dropped names** (Fes, شفشاون, Hassan II, console, أتاي). The fix is a preservation check: names, places, numbers and key terms in the original must appear in the result.
2. **Latin-script Darija answered in English** (3 cases). The language detector treats Latin-script Darija as English, so the language guard never fires. The fix is a Darija detector for Latin script.

With both, the deterministic validation would have flagged all 11 failures. That is a projection from these rows; neither check exists yet.

**Recommendation.**
- For low and medium complexity, use one model call, then deterministic validation.
- Only when validation fails, make one targeted repair call (for example "keep: Fes; write in Darija"). Measured on these rows, that would happen in about 11/68 = 16% of cases.
- Keep the model evaluation for Advanced mode and high-complexity prompts. There, a different model should do the grading, not the one that wrote the prompt, and it must be measured on high-complexity cases, which this set lacks.

Quality is protected by the repair step, not dropped.

## 5. Recommended configuration (proposed, not applied)

| Setting | Now | Proposed |
|---|---|---|
| Interactive path | compile + evaluate when time allows | **1 call** (compile), then deterministic validation; 1 repair call only on failure |
| Interactive primary | router: utility ranking | **Bolt** |
| Interactive fallback | router | Lightning for en/fr; then local |
| Advanced path (opt-in, high complexity) | same as interactive | Super-VL compile + evaluation by a different model; 30 s deadline, stated in the UI |
| Router rule | utility = quality·w + speed·w, floor 0.55 | **quality band**: among models within 3 points of the best quality for the prompt's language, take the fastest; floor 0.80 |
| `NVIDIA_MODEL` (fixed mode) | `moonshotai/kimi-k3.1-pro` (unresponsive) | `nvidia/nemotron-3.5-bolt-e4b` |
| Deadlines | 10 s hard, 5 s target | unchanged for interactive |
| Paid fallback | off | off |

Why the band rule: the current utility formula, run with these measured scores (checked with the router code), picks Lightning first in 7 of 12 language × complexity combinations. That includes low-complexity Arabic and Darija, where Lightning answered in the wrong language 25-50% of the time. It wins because it is about 1.7 s faster. That is the "fast but worse" pick you asked to avoid. The band rule never trades more than 3 quality points for speed.

Note: `app/engine/model_scores.json` is now on disk, so a restarted API would route this way until the rule changes. The API running now was started before the router existed and is unaffected.
