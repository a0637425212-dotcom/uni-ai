"""Measure the engine end to end on the holdout prompts (small, free; not the full benchmark).

  quick     Quick Optimize as shipped: router (interactive pool), 1 compile call, deterministic
            validation, 1 repair call only when validation fails.
  baseline  The previous interactive path on the same prompts: compile + model evaluation, one fixed
            model (Bolt), no validation. Gives a like-for-like latency and token comparison.
  deep      Deep Optimize as shipped on a sample: advanced pool, validation/repair, independent evaluation.

Facts are checked against a hand-written must-keep list per case (plain substring match, written
independently of the validator). Language is checked with the validator's detector, so that column
is not independent. Results: evaluations/results/engine-<timestamp>.json and a printed summary.

Usage (from the repo root or anywhere):
  apps/api/.venv/Scripts/python evaluations/measure_engine.py                 # quick + baseline + deep sample
  apps/api/.venv/Scripts/python evaluations/measure_engine.py --runs quick --cases h-en-dev,h-ar-dev
  apps/api/.venv/Scripts/python evaluations/measure_engine.py --dry-run       # no network: local engine only
"""

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
os.chdir(ROOT / "apps" / "api")  # settings read apps/api/.env
# Keep measurement out of the live router metrics.
os.environ.setdefault("UNI_ROUTER_METRICS_PATH", str(Path(tempfile.gettempdir()) / "uni-measure-metrics.json"))

from app.config import get_settings  # noqa: E402
from app.engine import architect  # noqa: E402
from app.engine.evaluator import heuristic_evaluation, model_evaluation  # noqa: E402
from app.engine.intent import analyze  # noqa: E402
from app.engine.openai_compat import nvidia_provider  # noqa: E402
from app.engine.pipeline import STYLE, run  # noqa: E402
from app.engine.providers import Deadline, NullProvider, ProviderError, build_provider  # noqa: E402
from app.engine.router import route  # noqa: E402
from app.engine.schemas import OptimizeRequest  # noqa: E402
from app.engine.skills import load_registry  # noqa: E402
from app.engine.validation import language_ok, language_profile, validate  # noqa: E402
from benchmark_providers import Recorder, norm, pct  # noqa: E402

HOLDOUT = Path(__file__).with_name("cases_validation_holdout.json")
RESULTS_DIR = Path(__file__).with_name("results")
BASELINE_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
DEEP_SAMPLE = ["h-en-dev", "h-fr-plan", "h-ar-report", "h-ary-lat-dev"]

# Facts each rewrite must keep; "a|b" means either form counts (other script, spelling, format).
MUST_KEEP = {
    "h-en-bikes": ["Atlas Trail Bikes", "Toubkal X2", "14,500|14500|14 500", "MAD|dirham", "80 km|80km", "120"],
    "h-en-email": ["Samira Benali", "Zellige Studio", "3 October|October 3|3 Oct|Oct 3", "discount"],
    "h-en-dev": ["Supabase", "Vercel", "Firebase"],
    "h-fr-hotel": ["Maison Nour", "Sidi Ifni", "Airbnb", "3 chambres|trois chambres", "900", "dirham|MAD|DH"],
    "h-fr-plan": ["Darna Pay", "Sénégal|Senegal", "20 000|20000|20 000|20 000", "€|euro", "TV|télé"],
    "h-fr-data": ["Tissage Amazigh", "2025", "5|cinq", "300"],
    "h-ar-shop": ["Nopal Maroc", "250", "درهم|MAD", "60", "الصبار"],
    "h-ar-report": ["Sahara Solar", "12", "الربع الثالث|Q3"],
    "h-ar-dev": ["Flutter", "الكاميرا|كاميرا|camera", "الإصدار|إصدار|الاصدار|version|النسخة"],
    "h-ary-ar-food": ["دار الزين|Dar Zine|Dar Zin", "الناظور|Nador", "15", "درهم|DH|MAD", "تيك توك|TikTok|تيكتوك", "الحريرة|حريرة|harira"],
    "h-ary-ar-gym": ["Fit Zone", "واتساب|WhatsApp", "الثمن|السعر|ثمن|سعر|price|prix"],
    "h-ary-lat-shop": ["Lalla Saida", "Nador|الناظور", "25", "instagram|انستغرام|إنستغرام", "weekend|ويكاند|ويكند|wikand"],
    "h-ary-lat-dev": ["Laravel", "CMI", "version|الإصدار|النسخة|lversion|فيرسيون"],
    "h-mix-fr-ary": ["Taziri Cosmetics", "10", "slides|diapositives|شرائح|slide", "techni|تقني"],
    "h-mix-fr-ary-2": ["Haddad", "14", "décembre|decembre|دجنبر|ديسمبر|december", "réunion|reunion|اجتماع|meeting|rendez"],
    "h-en-image": ["Midjourney", "Aït Benhaddou|Ait Benhaddou", "dawn|sunrise", "2:3", "people"],
}


def kept(case_id: str, text: str) -> tuple[float, list[str]]:
    t = norm(text)
    items = MUST_KEEP[case_id]
    missing = [k for k in items if not any(norm(alt) in t for alt in k.split("|"))]
    return 1 - len(missing) / len(items), missing


def row_common(case: dict, text: str, wall_ms: int) -> dict:
    share, missing = kept(case["id"], text)
    v = validate(case["prompt"], text, analyze(case["prompt"]))
    return {
        "case": case["id"],
        "lang": case["lang"],
        "latency_ms": wall_ms,
        "keep": round(share, 3),
        "missing": missing,
        "lang_ok": language_ok(language_profile(case["prompt"]), language_profile(text)),
        "hard_issues": [f"{i.code}:{i.detail}" for i in v.hard],
        "optimized": text,
    }


async def measure_engine(case: dict, provider, registry, mode: str, settings) -> dict:
    rec = Recorder(provider)
    req = OptimizeRequest(prompt=case["prompt"], mode=mode)
    started = time.perf_counter()
    res = (
        await run(
            req,
            registry,
            rec,
            settings.engine_max_refinements,
            deadline=Deadline.after(settings.engine_deadline_ms / 1000),
            target=Deadline.after(settings.engine_target_ms / 1000),
            deep_deadline=Deadline.after(settings.engine_deep_deadline_ms / 1000),
            deep_target=Deadline.after(settings.engine_deep_target_ms / 1000),
        )
    ).response
    wall = int((time.perf_counter() - started) * 1000)
    return {
        **row_common(case, res.optimized, wall),
        "run": mode,
        "ai": res.engine_mode == "ai",
        "resolved": res.resolved_mode,
        "model": res.model,
        "evaluator": res.evaluator_model,
        "status": res.validation.status if res.validation else None,
        "repair": bool(res.validation and res.validation.repair_attempted),
        "fixed": res.validation.fixed if res.validation else [],
        "calls": [{"purpose": p, "ms": ms, "ok": ok} for p, ms, ok in rec.calls],
        "input_tokens": res.usage.input_tokens if res.usage else 0,
        "output_tokens": res.usage.output_tokens if res.usage else 0,
        "score": res.evaluation.overall,
        "score_method": res.evaluation.method,
        "warnings": res.warnings,
    }


async def measure_baseline(case: dict, provider, registry, settings) -> dict:
    """The pre-change interactive path: compile, then a model evaluation, no validation."""
    analysis = analyze(case["prompt"])
    routed = route(registry, case["prompt"], analysis, STYLE["quick"])
    system, user = architect.compile_messages(case["prompt"], analysis, routed, STYLE["quick"], "generic", None, None)
    calls, tin, tout = [], 0, 0
    started = time.perf_counter()
    text, score, ai = case["prompt"], None, False
    try:
        t0 = time.perf_counter()
        out = await provider.generate_json(system=system, user=user, schema=architect.COMPILE_SCHEMA)
        calls.append({"purpose": "compile", "ms": int((time.perf_counter() - t0) * 1000), "ok": True})
        tin, tout, ai = tin + out.input_tokens, tout + out.output_tokens, True
        text = str(out.data["optimized_prompt"]).strip()
        esys, euser = architect.evaluate_messages(case["prompt"], text, "generic")
        t0 = time.perf_counter()
        ev = await provider.generate_json(system=esys, user=euser, schema=architect.EVALUATE_SCHEMA, max_tokens=4000)
        calls.append({"purpose": "evaluate", "ms": int((time.perf_counter() - t0) * 1000), "ok": True})
        tin, tout = tin + ev.input_tokens, tout + ev.output_tokens
        score = model_evaluation(ev.data["criteria"]).overall
    except (ProviderError, KeyError, TypeError, ValueError) as exc:
        calls.append({"purpose": "error", "ms": 0, "ok": False, "error": getattr(exc, "kind", type(exc).__name__)})
    wall = int((time.perf_counter() - started) * 1000)
    return {
        **row_common(case, text, wall),
        "run": "baseline",
        "ai": ai,
        "model": BASELINE_MODEL,
        "calls": calls,
        "input_tokens": tin,
        "output_tokens": tout,
        "score": score if score is not None else heuristic_evaluation(case["prompt"], text, analysis, 0).overall,
        "score_method": "model" if score is not None else "heuristic",
    }


def summarize(rows: list[dict]) -> dict:
    def mean(key, sub=None):
        vals = [float(r[key]) for r in (sub or rows)]
        return round(statistics.fmean(vals), 3) if vals else None

    lat = [r["latency_ms"] for r in rows]
    compile_ms = [c["ms"] for r in rows for c in r["calls"] if c["purpose"] == "compile" and c["ok"]]
    out = {
        "n": len(rows),
        "ai_rate": mean("ai"),
        "latency_mean_ms": int(statistics.fmean(lat)) if lat else None,
        "latency_p50_ms": pct(lat, 0.5),
        "latency_p95_ms": pct(lat, 0.95),
        "within_5s": round(sum(v <= 5000 for v in lat) / len(lat), 3) if lat else None,
        "within_10s": round(sum(v <= 10000 for v in lat) / len(lat), 3) if lat else None,
        "compile_p50_ms": pct(compile_ms, 0.5),
        "calls_mean": round(statistics.fmean(len([c for c in r["calls"] if c["ok"]]) for r in rows), 2) if rows else None,
        "keep_mean": mean("keep"),
        "all_facts_kept": round(sum(r["keep"] == 1 for r in rows) / len(rows), 3) if rows else None,
        "lang_ok": mean("lang_ok"),
        "hard_issue_rate": round(sum(bool(r["hard_issues"]) for r in rows) / len(rows), 3) if rows else None,
        "input_tokens_mean": int(statistics.fmean(r["input_tokens"] for r in rows)) if rows else None,
        "output_tokens_mean": int(statistics.fmean(r["output_tokens"] for r in rows)) if rows else None,
        "models": dict(sorted({m: sum(r.get("model") == m for r in rows) for m in {r.get("model") for r in rows}}.items(), key=str)),
    }
    if rows and "status" in rows[0]:
        out["repair_rate"] = mean("repair")
        out["status"] = {s: sum(r["status"] == s for r in rows) for s in ("passed", "repaired", "failed", "skipped")}
    out["by_lang"] = {
        lang: {"n": len(sub), "latency_p50_ms": pct([r["latency_ms"] for r in sub], 0.5), "keep_mean": mean("keep", sub)}
        for lang in ("en", "fr", "ar", "ary")
        if (sub := [r for r in rows if r["lang"] == lang])
    }
    return out


async def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="quick,baseline,deep", help="comma list of quick, baseline, deep")
    ap.add_argument("--cases", default="all", help="comma list of holdout case ids (deep uses its sample unless set)")
    ap.add_argument("--dry-run", action="store_true", help="no network: the local engine answers")
    args = ap.parse_args(argv)

    settings = get_settings()
    if settings.engine_paid_fallback:
        print("Refusing to run: UNI_ENGINE_PAID_FALLBACK must stay false for measurement.")
        return 2
    registry = load_registry(settings.skills_dir)
    cases = json.loads(HOLDOUT.read_text(encoding="utf-8"))["cases"]
    chosen = cases if args.cases == "all" else [c for c in cases if c["id"] in args.cases.split(",")]
    runs = args.runs.split(",")

    engine = NullProvider() if args.dry_run else build_provider(settings)
    fixed = NullProvider() if args.dry_run else nvidia_provider(settings, model=BASELINE_MODEL, max_retries=0,
                                                                 extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    print(f"engine provider: {getattr(engine, 'name', '?')} | paid fallback: off | cases: {len(chosen)} | runs: {runs}")

    rows: dict[str, list[dict]] = {r: [] for r in runs}
    for run_name in runs:
        subset = chosen if (run_name != "deep" or args.cases != "all") else [c for c in cases if c["id"] in DEEP_SAMPLE]
        for case in subset:
            if run_name == "baseline":
                row = await measure_baseline(case, fixed, registry, settings)
            else:
                row = await measure_engine(case, engine, registry, run_name, settings)
            rows[run_name].append(row)
            print(
                f"{run_name:8} {case['id']:15} {row['latency_ms']:>6} ms  calls={len(row['calls'])} "
                f"keep={row['keep']:.0%} lang={'ok' if row['lang_ok'] else 'NO'} "
                f"status={row.get('status', '-')} model={(row.get('model') or 'local').split('/')[-1][:22]}"
                + (f" missing={row['missing']}" if row["missing"] else "")
            )

    report = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "dry_run": args.dry_run,
        "settings": {
            "deadline_ms": settings.engine_deadline_ms,
            "target_ms": settings.engine_target_ms,
            "deep_deadline_ms": settings.engine_deep_deadline_ms,
            "quality_floor": settings.router_quality_floor,
            "quality_band": settings.router_quality_band,
        },
        "summary": {k: summarize(v) for k, v in rows.items() if v},
        "rows": rows,
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    out = RESULTS_DIR / f"engine-{datetime.now(UTC).strftime('%Y-%m-%dT%H-%M-%SZ')}{'-dry' if args.dry_run else ''}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], indent=2, ensure_ascii=False))
    print(f"\nwritten: {out.relative_to(ROOT)}")
    if hasattr(engine, "aclose"):
        await engine.aclose()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
