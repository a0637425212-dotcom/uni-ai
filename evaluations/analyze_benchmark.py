"""Detailed model comparison from a benchmark results file (no network, no model calls).

    cd apps/api
    uv run python ../../evaluations/analyze_benchmark.py ../../evaluations/results/benchmark-<ts>.json

Writes <file>-report.json next to the input and prints a JSON summary. It also checks whether the
second (evaluation) call adds information over UNI's deterministic checks: the rule-based score is
recomputed on every AI-written prompt, and both scores are compared to the objective measures
(facts kept, output language, invented numbers).
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.engine.evaluator import heuristic_evaluation  # noqa: E402
from app.engine.intent import analyze  # noqa: E402
from app.engine.router import route  # noqa: E402
from app.engine.skills import load_registry  # noqa: E402

CASES = {c["id"]: c for c in json.loads((ROOT / "evaluations" / "cases_multilingual.json").read_text("utf-8"))["cases"]}
TIMEOUT = "didn't answer in time"
EVAL_DEGRADED = "quality check didn't complete"


def pct(values, q):
    if not values:
        return None
    v = sorted(values)
    return int(v[min(len(v) - 1, int(q * len(v)))])


def mean(values, digits=3):
    values = [float(x) for x in values]
    return round(statistics.fmean(values), digits) if values else None


def lat(values):
    return {"mean": mean(values, 0), "p50": pct(values, 0.5), "p95": pct(values, 0.95), "n": len(values)}


def pearson(xs, ys):
    if len(xs) < 3 or len(set(xs)) < 2 or len(set(ys)) < 2:
        return None
    return round(statistics.correlation(xs, ys), 2)


def model_report(rows, registry, composite):
    ok = [r for r in rows if r["ai_ok"]]
    out = {
        "cases": len(rows),
        "latency_case_ms": lat([r["latency_ms"] for r in ok]),
        "latency_case_all_ms": lat([r["latency_ms"] for r in rows]),
        "compile_ms": lat([r["compile_ms"] for r in ok if r.get("compile_ms")]),
        "evaluate_ms": lat([r["evaluate_ms"] for r in ok if r.get("evaluate_ms")]),
        "compile_within_2s": mean([bool(r.get("compile_ms")) and r["compile_ms"] <= 2000 for r in rows]),
        "compile_within_5s": mean([bool(r.get("compile_ms")) and r["compile_ms"] <= 5000 for r in rows]),
        "compile_within_10s": mean([bool(r.get("compile_ms")) and r["compile_ms"] <= 10000 for r in rows]),
        "composite": mean([composite(r) for r in rows], 1),
        "quality_model_self": mean([r["quality"] for r in ok if r["quality_method"] == "model"], 2),
        "skill_precision": mean([r["skill_p"] for r in rows]),
        "skill_recall": mean([r["skill_r"] for r in rows]),
        "facts_kept": mean([r["keep"] for r in rows]),
        "facts_kept_ai": mean([r["keep"] for r in ok]),
        "output_language_ok": mean([r["out_lang"] for r in rows]),
        "output_language_ok_ai": mean([r["out_lang"] for r in ok]),
        "intent_language_ok": mean([r["intent_lang"] for r in rows]),
        "invented_number_cases": sum(1 for r in rows if r["invented"]),
        "json_ok_compile": mean([r["ai_ok"] for r in rows]),
        "json_ok_evaluate": mean([not any(EVAL_DEGRADED in w for w in r["warnings"]) for r in ok]),
        "timeout_rate": mean([any(TIMEOUT in w for w in r["warnings"]) for r in rows]),
        "fallback_rate": mean([not r["ai_ok"] for r in rows]),
        "tokens_in_per_case": mean([r["input_tokens"] for r in ok], 0),
        "tokens_out_per_case": mean([r["output_tokens"] for r in ok], 0),
        "by_lang": {},
    }
    for lang in ("en", "fr", "ar", "ary"):
        sub = [r for r in rows if r["lang"] == lang]
        if sub:
            out["by_lang"][lang] = {
                "composite": mean([composite(r) for r in sub], 1),
                "facts_kept": mean([r["keep"] for r in sub]),
                "output_language_ok": mean([r["out_lang"] for r in sub]),
                "skill_recall": mean([r["skill_r"] for r in sub]),
                "fallback_rate": mean([not r["ai_ok"] for r in sub]),
                "compile_p50_ms": pct([r["compile_ms"] for r in sub if r.get("compile_ms")], 0.5),
            }
    return out


def eval_study(all_rows, registry):
    """Model self-evaluation vs the deterministic checks, on the same AI-written prompts."""
    pairs = []
    for model, rows in all_rows.items():
        for r in rows:
            if not r["ai_ok"] or r["quality_method"] != "model":
                continue
            case = CASES[r["case"]]
            analysis = analyze(case["prompt"])
            routed = route(registry, case["prompt"], analysis, "professional")
            n_domain = sum(1 for x in routed if x.skill.meta.category != "core")
            heur = heuristic_evaluation(case["prompt"], r["optimized"], analysis, n_domain).overall
            objective = (r["keep"] + float(r["out_lang"]) + (0.0 if r["invented"] else 1.0)) / 3
            pairs.append(
                {
                    "model": model,
                    "case": r["case"],
                    "complexity": analysis.complexity,
                    "model_score": r["quality"],
                    "heuristic_score": heur,
                    "objective": round(objective, 3),
                    "evaluate_ms": r.get("evaluate_ms"),
                    "model_would_refine_pro": r["quality"] < 7.0,
                    "heuristic_would_refine_pro": heur < 7.0,
                }
            )
    by_cx = {}
    for cx in ("low", "medium", "high"):
        sub = [p for p in pairs if p["complexity"] == cx]
        if sub:
            by_cx[cx] = {
                "n": len(sub),
                "model_score_mean": mean([p["model_score"] for p in sub], 2),
                "heuristic_score_mean": mean([p["heuristic_score"] for p in sub], 2),
                "model_refine_rate": mean([p["model_would_refine_pro"] for p in sub]),
                "evaluate_ms_p50": pct([p["evaluate_ms"] for p in sub if p["evaluate_ms"]], 0.5),
            }
    imperfect = [p for p in pairs if p["objective"] < 1.0]
    return {
        "pairs": len(pairs),
        "model_score_mean": mean([p["model_score"] for p in pairs], 2),
        "heuristic_score_mean": mean([p["heuristic_score"] for p in pairs], 2),
        "corr_model_vs_objective": pearson([p["model_score"] for p in pairs], [p["objective"] for p in pairs]),
        "corr_heuristic_vs_objective": pearson([p["heuristic_score"] for p in pairs], [p["objective"] for p in pairs]),
        "corr_model_vs_heuristic": pearson([p["model_score"] for p in pairs], [p["heuristic_score"] for p in pairs]),
        "objective_failures": len(imperfect),
        "objective_failures_flagged_by_model_below_7": sum(p["model_would_refine_pro"] for p in imperfect),
        "objective_failures_mean_model_score": mean([p["model_score"] for p in imperfect], 2),
        "model_refine_rate_pro": mean([p["model_would_refine_pro"] for p in pairs]),
        "by_complexity": by_cx,
        "rows": pairs,
    }


def main(path: str) -> None:
    sys.path.insert(0, str(ROOT / "evaluations"))
    from benchmark_providers import composite  # noqa: PLC0415

    report = json.loads(Path(path).read_text("utf-8"))
    registry = load_registry(get_settings().skills_dir)
    out = {
        "source": path,
        "started": report["started"],
        "unresponsive": report.get("unresponsive", {}),
        "skipped": report.get("skipped", {}),
        "router_recall": report.get("router_recall"),
        "models": {m: model_report(rows, registry, composite) for m, rows in report["rows"].items()},
        "evaluation_study": eval_study(report["rows"], registry),
    }
    target = Path(path).with_name(Path(path).stem + "-report.json")
    target.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    slim = {**out, "evaluation_study": {k: v for k, v in out["evaluation_study"].items() if k != "rows"}}
    print(json.dumps(slim, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
