# Provider benchmark · 2026-11-25T13-21-53Z

Endpoint: `none (dry run)` · mode: professional · refinements: 0 · cases: 16 (en, fr, ar, ary)

Quality is the engine's own evaluation, graded by the same model (self-assessment, not an independent judge).

## Availability


## Summary

| model | composite | AI ok | skill P / R | intent lang | facts kept | output lang | invented | quality | compile p50 / p95 | compile ≤5 s / ≤10 s | evaluate p50 | case p50 | tokens in / out |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `local-engine (dry run)` | 62.7 | 0% | 0.84 / 0.75 | 100% | 100% | 25% | 0 | – | – / – | 0% / 0% | – | – | 0 / 0 |

## By language (composite · facts kept · output lang · skill recall)

| model | en | fr | ar | ary |
|---|---|---|---|---|
| `local-engine (dry run)` | 77.6 · 100% · 100% · 0.75 | 61.0 · 100% · 0% · 0.88 | 56.4 · 100% · 0% · 0.62 | 55.6 · 100% · 0% · 0.75 |

Router recall of expected skills (model-independent): 75%

## Fell back to the local engine

- `local-engine (dry run)` · en-ad: AI engine not configured. Used the local engine instead (no AI call).
- `local-engine (dry run)` · en-bug: AI engine not configured. Used the local engine instead (no AI call).
- `local-engine (dry run)` · en-research: AI engine not configured. Used the local engine instead (no AI call).
- `local-engine (dry run)` · en-image: AI engine not configured. Used the local engine instead (no AI call).
- `local-engine (dry run)` · fr-ad: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like FR but the result looks like EN.
- `local-engine (dry run)` · fr-archi: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like FR but the result looks like EN.
- `local-engine (dry run)` · fr-brand: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like FR but the result looks like EN.
- `local-engine (dry run)` · fr-research: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like FR but the result looks like EN.
- `local-engine (dry run)` · ar-ad: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like AR but the result looks like EN.
- `local-engine (dry run)` · ar-research: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like AR but the result looks like EN.
- `local-engine (dry run)` · ar-bug: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like AR but the result looks like EN.
- `local-engine (dry run)` · ar-image: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.; Your prompt looks like AR but the result looks like EN.
- `local-engine (dry run)` · ary-ar-ad: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.
- `local-engine (dry run)` · ary-latin-ad: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.
- `local-engine (dry run)` · ary-ar-brand: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.
- `local-engine (dry run)` · ary-latin-dev: AI engine not configured. Used the local engine instead (no AI call).; The local engine adds its guidance in English. The AI engine writes fully in your language.
