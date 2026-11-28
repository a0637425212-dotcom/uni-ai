# Quick / Deep engine · measured 2026-11-25

Source: `engine-2026-11-25T14-54-23Z.json` (run 1: quick, baseline, deep) and `engine-2026-11-25T15-01-37Z.json` (run 2: quick and deep, after the fixes below). Script: `evaluations/measure_engine.py`.

**Setup.** NVIDIA hosted trial API, router on (`UNI_ENGINE_ROUTING=auto`), paid fallback off. The 16 prompts come from `cases_validation_holdout.json`: 4 English, 3 French, 3 Arabic, 6 Darija (Arabic script, Latin script, mixed with French). Their names (Atlas Trail Bikes, Samira Benali, Fit Zone, Lalla Saida…) are not in the validator's gazetteer. Facts are checked against a hand-written must-keep list per case, by plain substring match, independently of the validator. The language column uses the validator's detector, so it is not independent.

**How far to trust it.** 16 prompts per Quick run and 4 for Deep. Hosted-trial latency depends on shared load: Deep's compile p50 went from 6.4 s in run 1 to 10.8 s in run 2 with the same model. None of these prompts was classified high complexity, so Auto chose Quick every time.

## Results

| | Quick, run 2 (shipped) | Quick, run 1 (before fixes) | Old path (compile + model evaluation), same prompts | Deep, run 2 |
|---|---|---|---|---|
| End-to-end p50 / p95 | **5.3 / 8.3 s** | 5.3 / 6.5 s | 9.9 / 10.8 s | 18.0 / 23.4 s |
| Mean | 5.4 s | 5.2 s | 9.7 s | 17.2 s |
| Under 5 s / under 10 s | 44% / 100% | 31% / 100% | 0% / 56% | 0% / 0% |
| Model calls per optimization | 1.19 | 1.06 | 2.0 | 2.0 |
| Repair calls | 3 of 16, all fixed | 2 of 16, 0 fixed (two bugs, below) | n/a | 0 of 4 |
| Returned as failed | 0 | 2 | n/a (no validation) | 0 |
| All must-keep facts present | **16 / 16** | 15 / 16 | 14 / 16 | 4 / 4 |
| Right language | 16 / 16 | 16 / 16 | 16 / 16 | 4 / 4 |
| Tokens in / out per optimization | 2412 / 437 | 2177 / 412 | 2583 / 810 | 3052 / 1370 |
| Models | Bolt 16 | Bolt 16 | Bolt (fixed) | Super-VL writes, Nano-omni reviews |

**Savings against the old path, same prompts.** Latency p50 −46% (9.9 → 5.3 s), output tokens −46% (810 → 437), total tokens −17% (3393 → 2849), calls −41% (2.0 → 1.19).

**Quality.** The old path lost a fact on 2 of 16 prompts ("Midjourney"; "Nador" written half in Latin, half in Arabic letters) and returned both as successes. Its model evaluation scored those outputs normally. Quick run 2 kept every fact. Validation caught the drops and one repair call fixed each: 3 repairs, 1.6 to 2.5 s each. Run 2 doesn't record which issue each repair fixed; responses now carry `validation.fixed` for that.

**Darija and Arabic.** Bolt answered every Arabic and Darija prompt in the right language and script family. Quick's Arabic p50 was 4.3 s, Darija 5.5 s.

## Problems the live run found (fixed, with regression tests)

1. **Deep's evaluator was not independent.** The endpoint serves Super-VL under another name (`private/nvidia/nemotron-3.5-super-120b-a12b`). Excluding the compiler by its returned name never matched, so Super-VL reviewed its own prompts. The pipeline caught this and warned "the quality score comes from the model that wrote the prompt". The same mismatch also sent the router's quality feedback for Super-VL to an unknown id. Fix: the router now returns the registry id and keeps the served name in `served_model`. Run 2: Nano-omni reviewed all 4.
2. **A repair was reported as attempted when it never ran.** After a 6.5 s compile, the router's time filter refused the repair without a call (Bolt's expected compile time, 5 s, was more than the time left). Fix: the repair call isn't filtered by expected compile time, since repairs are short (1.0 to 2.5 s measured); the hard deadline still bounds it. `repair_attempted` is now true only when a repair answered.
3. **Validator false positive in Darija.** "بلا ما نذكر الثمن" rewritten as "ما تذكرش الثمن" keeps the constraint, but the check looked for the exact verb form. Fix: Arabic-script constraint words match on a light stem.
4. **Transliterated names counted as dropped.** "Lalla Saida f Nador" written as "لالة سعيدة ف الناظور" in an Arabic-script answer. Fix: a Latin name counts as kept when its consonant skeleton matches consecutive Arabic words. Nador and nine other Moroccan cities were also added to the gazetteer. Nador comes from this holdout, so that one entry is no longer an independent test.

After the fixes, the validator still flags 0 of 63 clean benchmark rows and catches every real failure among the 76 benchmark rows and all 38 holdout defects (`tests/test_validation.py`).

## Not measured yet

- High-complexity prompts: Auto → Deep, and Deep's refinement rounds.
- Deep at a larger sample; its latency moved a lot between two runs.
- The same prompts typed in the real extension (the engine was called in-process here; HTTP adds little).
