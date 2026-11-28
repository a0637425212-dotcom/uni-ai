"""Benchmark NVIDIA-hosted models on UNI's full engine (intent → skill router → architect → evaluator).

Run from apps/api so its settings and .env are used:

    cd apps/api
    # local engine only, no network
    uv run python ../../evaluations/benchmark_providers.py --dry-run
    # auto-discovered DeepSeek / Kimi / Qwen / Llama / Nemotron models
    uv run python ../../evaluations/benchmark_providers.py
    uv run python ../../evaluations/benchmark_providers.py --models moonshotai/kimi-k3.1-pro --cases en-ad,ary-latin-ad
    # the router's registry (app/engine/models.json) with each model's own settings; write the router's scores
    uv run python ../../evaluations/benchmark_providers.py --models registry --write-scores

Uses NVIDIA's free developer API (development/evaluation use). Never calls a paid provider.
Each case makes 2 model calls (compile + evaluate; refinement is off unless --refinements N).

Metrics per case (all reported, composite is only a summary):
  ai_ok          the model returned usable structured output (else the engine fell back to local)
  router_recall  expected domain skills the router offered (model-independent)
  skill_p / skill_r  precision / recall of the final domain skills vs expected
  intent_lang    the model's intent.language matches the case language
  keep           share of must-keep facts present in the optimized prompt
  out_lang       optimized prompt is in the expected language (UNI's own detector)
  invented       cases where the engine's guard found numbers that weren't in the original
  quality        the engine's evaluation score /10 (graded by the same model: self-assessment)
  latency, provider_ms, tokens; compile_ms / evaluate_ms per call (what the router plans with)
"""

from __future__ import annotations

import argparse
import asyncio
import json
import statistics
import sys
import time
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app.config import get_settings  # noqa: E402
from app.engine.evaluator import guards  # noqa: E402
from app.engine.intent import analyze, detect_language  # noqa: E402
from app.engine.model_router import DEFAULT_SCORES, ModelSpec  # noqa: E402
from app.engine.model_router import load_registry as load_models  # noqa: E402
from app.engine.nvidia_models import benchmark_candidates, list_models, validate_model  # noqa: E402
from app.engine.openai_compat import nvidia_provider  # noqa: E402
from app.engine.pipeline import run  # noqa: E402
from app.engine.providers import NullProvider, ProviderError  # noqa: E402
from app.engine.router import route  # noqa: E402
from app.engine.schemas import OptimizeRequest  # noqa: E402
from app.engine.skills import load_registry  # noqa: E402

CASES_FILE = Path(__file__).with_name("cases_multilingual.json")
RESULTS_DIR = Path(__file__).with_name("results")
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_LANG_ALIASES = {"darija": "ary", "ar-ma": "ary", "moroccan arabic": "ary", "moroccan darija": "ary"}


def norm(text: str) -> str:
    return unicodedata.normalize("NFKC", text).translate(_DIGITS).casefold()


def norm_lang(code: str | None) -> str:
    c = (code or "").strip().lower()
    c = _LANG_ALIASES.get(c, c)
    return c.split("-")[0] if c not in {"ary"} else c


def lang_ok(expected: str, actual: str) -> bool:
    if expected == "ary":  # Darija is often written in Arabic script; either form counts
        return actual in {"ary", "ar"}
    return actual == expected


class Recorder:
    """Wraps a provider to time each call by purpose (compile / evaluate / refine)."""

    def __init__(self, inner):
        self.inner = inner
        self.name, self.model, self.paid = inner.name, inner.model, getattr(inner, "paid", False)
        self.credentials = getattr(inner, "credentials", "none")
        self.calls: list[tuple[str, int, bool]] = []

    @property
    def configured(self) -> bool:
        return self.inner.configured

    async def generate_json(self, **kwargs):
        hint = kwargs.get("hint")
        purpose = hint.purpose if hint else "compile"
        started = time.perf_counter()
        try:
            out = await self.inner.generate_json(**kwargs)
        except ProviderError:
            self.calls.append((purpose, int((time.perf_counter() - started) * 1000), False))
            raise
        self.calls.append((purpose, int((time.perf_counter() - started) * 1000), True))
        return out


def domain(ids) -> set[str]:
    return {i for i in ids if not i.startswith("core.")}


async def bench_case(case, provider, registry, refinements: int) -> dict:
    req = OptimizeRequest(prompt=case["prompt"], platform="generic", mode="professional")
    analysis = analyze(req.prompt)
    routed = domain(r.skill.id for r in route(registry, req.prompt, analysis, req.mode))
    expected = set(case["expect_skills"])

    rec = Recorder(provider)
    started = time.perf_counter()
    res = (await run(req, registry, rec, refinements)).response
    wall_ms = int((time.perf_counter() - started) * 1000)
    compile_ms = next((ms for purpose, ms, ok in rec.calls if purpose == "compile" and ok), None)
    evaluate_ms = next((ms for purpose, ms, ok in rec.calls if purpose == "evaluate" and ok), None)

    final = domain(s.id for s in res.skills)
    optimized_n = norm(res.optimized)
    kept = [k for k in case["must_keep"] if any(norm(alt) in optimized_n for alt in k.split("|"))]
    out_lang = detect_language(res.optimized)
    # Only the "numbers you didn't write" guard; its other warnings (language, length) are measured separately.
    invented = sum(w.startswith("The optimized prompt contains numbers") for w in guards(req.prompt, res.optimized, analysis))
    return {
        "case": case["id"],
        "lang": case["lang"],
        "ai_ok": res.engine_mode == "ai",
        "warnings": res.warnings,
        "router_recall": len(expected & routed) / len(expected),
        "skill_p": (len(expected & final) / len(final)) if final else 0.0,
        "skill_r": len(expected & final) / len(expected),
        "intent_lang": lang_ok(case["lang"], norm_lang(res.intent.language)),
        "intent_lang_raw": res.intent.language,
        "keep": len(kept) / len(case["must_keep"]),
        "missing": [k for k in case["must_keep"] if k not in kept],
        "out_lang": lang_ok(case["expect_lang"], out_lang),
        "out_lang_raw": out_lang,
        "invented": invented,
        "quality": res.evaluation.overall,
        "quality_method": res.evaluation.method,
        "latency_ms": wall_ms,
        "compile_ms": compile_ms,
        "evaluate_ms": evaluate_ms,
        "provider_ms": res.usage.provider_ms if res.usage else 0,
        "input_tokens": res.usage.input_tokens if res.usage else 0,
        "output_tokens": res.usage.output_tokens if res.usage else 0,
        "calls": res.usage.calls if res.usage else 0,
        "model": res.model,
        "optimized": res.optimized,
    }


def composite(r: dict) -> float:
    f1 = 0.0 if not (r["skill_p"] + r["skill_r"]) else 2 * r["skill_p"] * r["skill_r"] / (r["skill_p"] + r["skill_r"])
    return round(
        100
        * (
            0.15 * r["ai_ok"]
            + 0.20 * f1
            + 0.25 * r["keep"]
            + 0.20 * r["out_lang"]
            + 0.10 * r["intent_lang"]
            + 0.10 * (r["quality"] / 10)
        )
        - 5 * r["invented"],
        1,
    )


def pct(values: list[int], q: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return int(ordered[min(len(ordered) - 1, int(q * len(ordered)))])


def mean_bool(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def summarize(rows: list[dict]) -> dict:
    def mean(key, subset=None):
        vals = [float(r[key]) for r in (subset or rows)]
        return round(statistics.fmean(vals), 3) if vals else None

    ok = [r for r in rows if r["ai_ok"]]
    return {
        "cases": len(rows),
        "ai_ok": mean("ai_ok"),
        "composite": round(statistics.fmean(composite(r) for r in rows), 1) if rows else None,
        "skill_p": mean("skill_p"),
        "skill_r": mean("skill_r"),
        "intent_lang": mean("intent_lang"),
        "keep": mean("keep"),
        "out_lang": mean("out_lang"),
        "invented": sum(r["invented"] for r in rows),
        "quality_ai": mean("quality", ok) if ok else None,
        "latency_p50_ms": int(statistics.median(r["latency_ms"] for r in ok)) if ok else None,
        "compile_p50_ms": pct([r["compile_ms"] for r in ok if r.get("compile_ms")], 0.5),
        "compile_p95_ms": pct([r["compile_ms"] for r in ok if r.get("compile_ms")], 0.95),
        "evaluate_p50_ms": pct([r["evaluate_ms"] for r in ok if r.get("evaluate_ms")], 0.5),
        "within_5s": mean_bool([bool(r.get("compile_ms")) and r["compile_ms"] <= 5000 for r in rows]),
        "within_10s": mean_bool([bool(r.get("compile_ms")) and r["compile_ms"] <= 10000 for r in rows]),
        "tokens_in": sum(r["input_tokens"] for r in rows),
        "tokens_out": sum(r["output_tokens"] for r in rows),
        "calls": sum(r["calls"] for r in rows),
        "by_lang": {
            lang: {
                "composite": round(statistics.fmean(composite(r) for r in sub), 1),
                "keep": mean("keep", sub),
                "out_lang": mean("out_lang", sub),
                "skill_r": mean("skill_r", sub),
                "ai_ok": mean("ai_ok", sub),
            }
            for lang in ("en", "fr", "ar", "ary")
            if (sub := [r for r in rows if r["lang"] == lang])
        },
    }


def ms(value) -> str:
    return f"{value / 1000:.1f} s" if value else "–"


def share(value) -> str:
    return f"{value:.0%}" if value is not None else "–"


def markdown(report: dict) -> str:
    out = [
        f"# Provider benchmark · {report['started']}",
        "",
        f"Endpoint: `{report['base_url']}` · mode: professional · refinements: {report['refinements']} · "
        f"cases: {report['case_count']} (en, fr, ar, ary)",
        "",
        "Quality is the engine's own evaluation, graded by the same model (self-assessment, not an independent judge).",
        "",
        "## Availability",
        "",
    ]
    for fam, ids in report["families"].items():
        out.append(f"- **{fam}**: {', '.join(f'`{i}`' for i in ids) if ids else 'not available on this endpoint'}")
    for mid, why in report.get("unresponsive", {}).items():
        out.append(f"- Not benchmarked, didn't answer a tiny probe request: `{mid}` ({why})")
    for mid, why in report.get("skipped", {}).items():
        out.append(f"- Not benchmarked, excluded from interactive use in the registry: `{mid}` ({why})")
    out += [
        "",
        "## Summary",
        "",
        "| model | composite | AI ok | skill P / R | intent lang | facts kept | output lang | invented | quality "
        "| compile p50 / p95 | compile ≤5 s / ≤10 s | evaluate p50 | case p50 | tokens in / out |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for model, s in sorted(report["summary"].items(), key=lambda kv: -(kv[1]["composite"] or 0)):
        out.append(
            f"| `{model}` | {s['composite']} | {s['ai_ok']:.0%} | {s['skill_p']:.2f} / {s['skill_r']:.2f} | "
            f"{s['intent_lang']:.0%} | {s['keep']:.0%} | {s['out_lang']:.0%} | {s['invented']} | "
            f"{s['quality_ai'] if s['quality_ai'] is not None else '–'} | "
            f"{ms(s.get('compile_p50_ms'))} / {ms(s.get('compile_p95_ms'))} | "
            f"{share(s.get('within_5s'))} / {share(s.get('within_10s'))} | {ms(s.get('evaluate_p50_ms'))} | "
            f"{ms(s['latency_p50_ms'])} | {s['tokens_in']} / {s['tokens_out']} |"
        )
    out += ["", "## By language (composite · facts kept · output lang · skill recall)", ""]
    langs = ("en", "fr", "ar", "ary")
    out.append("| model | " + " | ".join(langs) + " |")
    out.append("|---|" + "---|" * len(langs))
    for model, s in report["summary"].items():
        cells = []
        for lang in langs:
            b = s["by_lang"].get(lang)
            cells.append(f"{b['composite']} · {b['keep']:.0%} · {b['out_lang']:.0%} · {b['skill_r']:.2f}" if b else "–")
        out.append(f"| `{model}` | " + " | ".join(cells) + " |")
    out += ["", f"Router recall of expected skills (model-independent): {report['router_recall']:.0%}", ""]
    failures = [(m, r) for m, rows in report["rows"].items() for r in rows if not r["ai_ok"]]
    if failures:
        out += ["## Fell back to the local engine", ""]
        out += [f"- `{m}` · {r['case']}: {'; '.join(r['warnings']) or 'no detail'}" for m, r in failures]
    return "\n".join(out) + "\n"


async def probe(settings, model: str, timeout_s: float) -> tuple[bool, str]:
    """One tiny, unstructured request with no retries: is the model answering right now?"""
    import openai

    client = openai.AsyncOpenAI(
        api_key=settings.nvidia_api_key.get_secret_value(), base_url=settings.nvidia_base_url, timeout=timeout_s, max_retries=0
    )
    started = time.perf_counter()
    try:
        await client.chat.completions.create(
            model=model, messages=[{"role": "user", "content": "Reply with the word ok."}], max_tokens=512
        )
    except openai.OpenAIError as exc:
        return False, f"{type(exc).__name__} after {time.perf_counter() - started:.0f}s"
    finally:
        await client.close()
    return True, f"answered in {time.perf_counter() - started:.1f}s"


async def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default="auto", help="comma-separated model ids, or 'auto' (discovered families)")
    ap.add_argument("--cases", default="", help="comma-separated case ids (default: all)")
    ap.add_argument("--refinements", type=int, default=0)
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between cases (free-tier politeness)")
    ap.add_argument("--max-models", type=int, default=6)
    ap.add_argument("--dry-run", action="store_true", help="local engine only: checks the harness, no network")
    ap.add_argument("--probe-timeout", type=float, default=45.0, help="skip models that don't answer a tiny request")
    ap.add_argument("--timeout", type=float, default=30.0, help="per-call timeout (no retries) in registry mode")
    ap.add_argument("--include-excluded", action="store_true", help="registry mode: also run non-interactive models")
    ap.add_argument("--write-scores", action="store_true", help="write app/engine/model_scores.json for the router")
    args = ap.parse_args(argv)

    settings = get_settings()
    registry = load_registry(settings.skills_dir)
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]
    if args.cases:
        wanted = set(args.cases.split(","))
        cases = [c for c in cases if c["id"] in wanted]

    families: dict[str, list[str]] = {}
    unresponsive: dict[str, str] = {}
    skipped: dict[str, str] = {}
    specs: dict[str, ModelSpec] = {}
    if args.dry_run:
        targets: dict[str, object] = {"local-engine (dry run)": NullProvider()}
    else:
        if not settings.nvidia_api_key:
            print("NVIDIA_API_KEY is not set (apps/api/.env). Use --dry-run to check the harness.", file=sys.stderr)
            return 2
        catalog = await list_models(settings)
        families = {k: [m.id for m in v] for k, v in benchmark_candidates(catalog).items()}
        if args.models == "registry":
            for spec in load_models():
                if spec.interactive or args.include_excluded:
                    specs[spec.id] = spec
                else:
                    ok, detail = await probe(settings, spec.id, args.probe_timeout)
                    print(f"probe {spec.id}: {detail} (excluded, not benchmarked)", flush=True)
                    skipped[spec.id] = f"{spec.excluded_reason} Probe now: {detail}"
            ids = list(specs)
        elif args.models == "auto":
            ids = [i for fam in families.values() for i in fam][: args.max_models]
        else:
            ids = [m.strip() for m in args.models.split(",") if m.strip()]
            for mid in ids:
                found, close = validate_model(mid, catalog)
                if not found:
                    print(f"Model {mid} is not available. Close matches: {', '.join(close) or 'none'}", file=sys.stderr)
                    return 2
        targets = {}
        for mid in ids:
            ok, detail = await probe(settings, mid, args.probe_timeout)
            print(f"probe {mid}: {detail}", flush=True)
            if ok and mid in specs:
                spec = specs[mid]
                targets[mid] = nvidia_provider(
                    settings,
                    model=mid,
                    reasoning_effort=spec.reasoning_effort,
                    max_tokens=spec.max_tokens,
                    timeout_seconds=args.timeout,
                    max_retries=0,
                    extra_body=spec.extra_body,
                )
            elif ok:
                targets[mid] = nvidia_provider(settings, model=mid)
            else:
                unresponsive[mid] = detail

    started = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    rows: dict[str, list[dict]] = {}
    for name, provider in targets.items():
        rows[name] = []
        for i, case in enumerate(cases):
            if i and not args.dry_run:
                await asyncio.sleep(args.delay)
            r = await bench_case(case, provider, registry, args.refinements)
            rows[name].append(r)
            print(
                f"{name:48} {case['id']:14} ai={'y' if r['ai_ok'] else 'n'} keep={r['keep']:.0%} "
                f"lang={r['out_lang_raw']:3} skills_r={r['skill_r']:.2f} {r['latency_ms']} ms",
                flush=True,
            )

    first = next(iter(rows.values()), [])
    report = {
        "started": started,
        "base_url": settings.nvidia_base_url if not args.dry_run else "none (dry run)",
        "refinements": args.refinements,
        "case_count": len(cases),
        "families": families,
        "unresponsive": unresponsive,
        "skipped": skipped,
        "router_recall": statistics.fmean(r["router_recall"] for r in first) if first else 0.0,
        "summary": {name: summarize(rs) for name, rs in rows.items()},
        "rows": rows,
    }
    RESULTS_DIR.mkdir(exist_ok=True)
    suffix = "-dry-run" if args.dry_run else ""
    (RESULTS_DIR / f"benchmark-{started}{suffix}.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    md_path = RESULTS_DIR / f"benchmark-{started}{suffix}.md"
    md_path.write_text(markdown(report), encoding="utf-8")
    print(f"\nWrote {md_path}")
    if args.write_scores and not args.dry_run:
        write_scores(report, f"evaluations/results/benchmark-{started}.json")
        print(f"Wrote {DEFAULT_SCORES}")
    return 0


def write_scores(report: dict, source: str) -> None:
    """The router's measured priors: quality per language and per-call latency."""
    models = {}
    for mid, s in report["summary"].items():
        models[mid] = {
            "composite": s["composite"],
            "by_lang": {
                lang: {"composite": b["composite"], "output_language_ok": b["out_lang"], "facts_kept": b["keep"]}
                for lang, b in s["by_lang"].items()
            },
            "ai_ok": s["ai_ok"],
            "latency_p50_ms": s.get("compile_p50_ms"),
            "latency_p95_ms": s.get("compile_p95_ms"),
            "evaluate_p50_ms": s.get("evaluate_p50_ms"),
            "cases": s["cases"],
        }
    payload = {
        "about": "Measured by evaluations/benchmark_providers.py. Composite 0-100; latency is per compile call.",
        "measured_at": report["started"],
        "source": source,
        "models": models,
    }
    DEFAULT_SCORES.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1:])))
