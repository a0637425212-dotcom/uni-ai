"""Phase 6a A/B harness: the user's request as written (A) against UNI.AI's upgraded prompt (B), sent to the
same target with the same settings, graded by deterministic checks and by a blind manual sheet.

What it measures, per case and per arm:
  task success      every output check passes (SQL runs and returns the right rows, DAX names exist, code
                    compiles and passes its asserts, facts and spoken words kept, the missing input is asked for)
  intent kept       the upgraded prompt keeps what the user said (prompt checks on B)
  correctness       the sql / dax / python graders (evaluations/ab/graders.py)
  usefulness        scored by hand on the blind sheet (1-5), never by length or structure
  latency, tokens   upgrade and target latency; provider token counts (marked "estimate" when chars / 4)
Length and heading counts are reported for information and never scored.

Modes (run from anywhere; settings come from apps/api/.env, keys stay server side):
  python evaluations/run_ab.py                          dry run: local upgrader, no network, no target answers
  python evaluations/run_ab.py --recorded answers.json  grade answers collected by hand in the real target
                                                        ({"case-id": {"A": "...", "B": "..."}})
  python evaluations/run_ab.py --live --limit 3         NVIDIA model as a stand-in target (free API), capped
  python evaluations/run_ab.py --score evaluations/results/ab-<stamp>   un-blind a filled-in scores.csv
  python evaluations/run_ab.py --regrade evaluations/results/ab-<stamp> grade saved answers again (no model call)

Media cases (an image or voice tool as the target) are never sent to a text model: the sheet lists both
prompts for a person to run in the real tool. A live run is a small sample, not a benchmark.
"""

import argparse
import asyncio
import csv
import json
import os
import random
import re
import statistics
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(HERE))
os.chdir(ROOT / "apps" / "api")  # settings read apps/api/.env
os.environ.setdefault("UNI_ROUTER_METRICS_PATH", str(Path(tempfile.gettempdir()) / "uni-measure-metrics.json"))

from ab.graders import grade  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.engine.adapters import profile_for  # noqa: E402
from app.engine.pipeline import run  # noqa: E402
from app.engine.providers import Deadline, NullProvider, build_provider  # noqa: E402
from app.engine.schemas import OptimizeRequest  # noqa: E402
from app.engine.skills import load_registry  # noqa: E402

CASES = HERE / "ab" / "cases.json"
RESULTS = HERE / "results"
LIVE_CAP = 6
TARGET_MAX_TOKENS = 2048
TARGET_TEMPERATURE = 0.2


# ---- upgrade (arm B's prompt) ------------------------------------------------------------------


async def upgrade(case: dict, provider, registry, settings, mode: str) -> dict:
    req = OptimizeRequest(prompt=case["prompt"], platform=case.get("platform", "generic"), mode=mode)
    started = time.perf_counter()
    res = (
        await run(
            req,
            registry,
            provider,
            settings.engine_max_refinements,
            deadline=Deadline.after(settings.engine_deadline_ms / 1000),
            target=Deadline.after(settings.engine_target_ms / 1000),
        )
    ).response
    return {
        "engine": res.engine_mode,  # "local" results are labelled local everywhere
        "model": res.model,
        "resolved_mode": res.resolved_mode,
        "optimized": res.optimized,
        "questions": res.clarifying_questions,
        "warnings": res.warnings,
        "skills": [s.id for s in res.skills],
        "domain": res.intent.domain,
        "task_type": res.intent.task_type,
        "latency_ms": int((time.perf_counter() - started) * 1000),
        "input_tokens": res.usage.input_tokens if res.usage else 0,
        "output_tokens": res.usage.output_tokens if res.usage else 0,
    }


# ---- target (the AI both prompts go to) ----------------------------------------------------------


class NvidiaTarget:
    """Plain chat completion, no system prompt: the prompt arrives as if pasted into the assistant."""

    label = "nvidia (stand-in target)"

    def __init__(self, settings, model: str):
        import openai

        key = settings.nvidia_api_key.get_secret_value() if settings.nvidia_api_key else None
        if not key:
            raise SystemExit("No NVIDIA key in apps/api/.env: a live run needs one.")
        self.model = model
        self._client = openai.AsyncOpenAI(api_key=key, base_url=settings.nvidia_base_url, timeout=90, max_retries=0)

    async def answer(self, prompt: str) -> dict:
        started = time.perf_counter()
        r = await self._client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=TARGET_MAX_TOKENS,
            temperature=TARGET_TEMPERATURE,
        )
        usage = getattr(r, "usage", None)
        text = (r.choices[0].message.content or "") if r.choices else ""
        return {
            "text": text,
            "finish": r.choices[0].finish_reason if r.choices else None,
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "input_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
            "output_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
            "tokens": "provider",
        }


class RecordedTarget:
    """Answers a person collected in the real target (ChatGPT, Claude, ...), same account and settings for A and B."""

    label = "recorded"

    def __init__(self, path: Path):
        self.model = path.name
        self._data = json.loads(path.read_text(encoding="utf-8"))

    def get(self, case_id: str, arm: str) -> dict | None:
        text = (self._data.get(case_id) or {}).get(arm)
        if text is None:
            return None
        return {"text": text, "latency_ms": None, "input_tokens": None, "output_tokens": len(text) // 4, "tokens": "estimate"}


# ---- grading and summary ---------------------------------------------------------------------------


def is_media(case: dict) -> bool:
    return profile_for(case.get("platform", "generic")).dedicated


def grade_case(case: dict, row: dict, exec_code: bool) -> None:
    row["prompt_checks"] = [
        grade(row["B"]["prompt"], c, on="prompt", user_prompt=case["prompt"]).to_dict() for c in case.get("prompt_checks", [])
    ]
    for arm in ("A", "B"):
        out = row[arm].get("output")
        text = out["text"] if out else None
        checks = [
            grade(text, c, on="output", user_prompt=case["prompt"], exec_code=exec_code).to_dict()
            for c in case.get("output_checks", [])
        ]
        row[arm]["checks"] = checks
        decided = [c["passed"] for c in checks if c["passed"] is not None]
        row[arm]["success"] = all(decided) if decided and len(decided) == len(checks) else None
    row["intent_kept"] = all(c["passed"] for c in row["prompt_checks"]) if row["prompt_checks"] else None
    a, b = row["A"]["success"], row["B"]["success"]
    row["deterministic"] = None if a is None or b is None else ("tie" if a == b else ("B" if b else "A"))


_HEADING = re.compile(r"(?m)^\s*(#{1,6}\s|\*\*[^*\n]{2,60}\*\*\s*$|<[a-z_]+>\s*$)")


def info(row: dict) -> dict:
    """For information only: never part of a score."""
    a, b = row["A"]["prompt"], row["B"]["prompt"]
    return {"length_ratio": round(len(b) / max(len(a), 1), 2), "headings_in_B": len(_HEADING.findall(b))}


def mean(xs: list) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.mean(xs), 1) if xs else None


def pct(xs: list[bool | None]) -> str:
    xs = [x for x in xs if x is not None]
    return f"{sum(xs)}/{len(xs)}" if xs else "-"


def summarize(rows: list[dict]) -> dict:
    def block(rs: list[dict]) -> dict:
        graded = [r for r in rs if r["deterministic"] is not None]
        return {
            "cases": len(rs),
            "graded": len(graded),
            "success_A": pct([r["A"]["success"] for r in rs]),
            "success_B": pct([r["B"]["success"] for r in rs]),
            "B_better": sum(r["deterministic"] == "B" for r in graded),
            "A_better": sum(r["deterministic"] == "A" for r in graded),
            "ties": sum(r["deterministic"] == "tie" for r in graded),
            "intent_kept": pct([r["intent_kept"] for r in rs]),
        }

    out = {"all": block(rows)}
    for key in ("category", "language"):
        for value in sorted({r[key] for r in rows}):
            out[f"{key}={value}"] = block([r for r in rows if r[key] == value])
    up = [r["upgrade"]["latency_ms"] for r in rows]
    out["latency_ms"] = {
        "upgrade_p50": int(statistics.median(up)) if up else None,
        "upgrade_max": max(up) if up else None,
        "target_A_mean": mean([(r["A"].get("output") or {}).get("latency_ms") for r in rows]),
        "target_B_mean": mean([(r["B"].get("output") or {}).get("latency_ms") for r in rows]),
    }
    out["tokens"] = {
        "upgrade_in_mean": mean([r["upgrade"]["input_tokens"] for r in rows]),
        "upgrade_out_mean": mean([r["upgrade"]["output_tokens"] for r in rows]),
        "target_A_in_mean": mean([(r["A"].get("output") or {}).get("input_tokens") for r in rows]),
        "target_B_in_mean": mean([(r["B"].get("output") or {}).get("input_tokens") for r in rows]),
        "target_A_out_mean": mean([(r["A"].get("output") or {}).get("output_tokens") for r in rows]),
        "target_B_out_mean": mean([(r["B"].get("output") or {}).get("output_tokens") for r in rows]),
    }
    out["info_not_scored"] = {
        "length_ratio_median": statistics.median([r["info"]["length_ratio"] for r in rows]) if rows else None,
        "cases_with_headings_in_B": sum(r["info"]["headings_in_B"] > 0 for r in rows),
    }
    return out


# ---- blind sheet -------------------------------------------------------------------------------


def blind(rows: list[dict], seed: int) -> tuple[str, list[dict], dict]:
    rng = random.Random(seed)  # noqa: S311 - a reproducible shuffle for blinding, not security
    items, key, md = (
        [],
        {},
        [
            "# Blind A/B sheet",
            "",
            "Score each pair without looking at run.json or key.json. Fill scores.csv: better (1, 2 or tie), "
            "usefulness 1-5 for each, intent kept (y/n) for each, correct (y/n/na). Length and headings earn nothing.",
            "",
        ],
    )
    n = 0
    for r in rows:
        media = r["media"]
        texts = {arm: (r[arm]["prompt"] if media else (r[arm].get("output") or {}).get("text")) for arm in ("A", "B")}
        if not media and (texts["A"] is None or texts["B"] is None):
            continue
        n += 1
        order = ["A", "B"]
        rng.shuffle(order)
        item = f"item-{n:02d}"
        key[item] = {"case": r["id"], "1": order[0], "2": order[1]}
        what = "prompt to run in " + r["platform"] if media else "answer"
        md += [f"## {item} ({r['category']}, {r['language']})", "", f"**Request:** {r['request']}", ""]
        if r.get("notes"):
            md += [f"*Rubric:* {r['notes']}", ""]
        for i, arm in enumerate(order, 1):
            md += [f"### {what.capitalize()} {i}", "", "````", texts[arm].strip(), "````", ""]
        items.append(
            {
                "item": item,
                "better": "",
                "usefulness_1": "",
                "usefulness_2": "",
                "intent_1": "",
                "intent_2": "",
                "correct_1": "",
                "correct_2": "",
                "notes": "",
            }
        )
    return "\n".join(md), items, key


def score(folder: Path) -> int:
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    with (folder / "scores.csv").open(encoding="utf-8-sig", newline="") as f:
        sheet = [r for r in csv.DictReader(f) if r.get("better", "").strip()]
    if not sheet:
        print("scores.csv has no filled rows yet.")
        return 1
    pref = {"A": 0, "B": 0, "tie": 0}
    use = {"A": [], "B": []}
    kept = {"A": [], "B": []}
    for r in sheet:
        k = key[r["item"]]
        b = r["better"].strip().lower()
        pref["tie" if b == "tie" else k[b]] += 1 if b in ("1", "2", "tie") else 0
        for i in ("1", "2"):
            arm = k[i]
            if r.get(f"usefulness_{i}", "").strip():
                use[arm].append(float(r[f"usefulness_{i}"]))
            if r.get(f"intent_{i}", "").strip():
                kept[arm].append(r[f"intent_{i}"].strip().lower().startswith("y"))
    lines = [
        f"# Manual A/B scores ({folder.name})",
        "",
        f"Pairs scored: {len(sheet)}",
        f"Preferred: B (upgraded) {pref['B']}, A (original) {pref['A']}, tie {pref['tie']}",
        f"Usefulness mean: A {mean(use['A'])}, B {mean(use['B'])}",
        f"Intent kept: A {pct(kept['A'])}, B {pct(kept['B'])}",
    ]
    (folder / "manual-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


# ---- main ----------------------------------------------------------------------------------------


def report_md(meta: dict, summary: dict, rows: list[dict]) -> str:
    s = summary["all"]
    lines = [
        f"# A/B run {meta['stamp']} ({meta['kind']})",
        "",
        f"Upgrader: {meta['upgrader']}. Target: {meta['target']}. Mode: {meta['mode']}. Cases: {s['cases']}.",
        "",
        "| scope | graded | success A | success B | B better | A better | ties | intent kept (B prompt) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, b in summary.items():
        if isinstance(b, dict) and "graded" in b:
            cells = [name, b["graded"], b["success_A"], b["success_B"], b["B_better"], b["A_better"], b["ties"], b["intent_kept"]]
            lines.append("| " + " | ".join(str(c) for c in cells) + " |")
    lines += [
        "",
        f"Latency (ms): {summary['latency_ms']}",
        f"Tokens: {summary['tokens']}",
        f"Information only, not scored: {summary['info_not_scored']}",
        "",
        "## Cases",
        "",
    ]
    for r in rows:
        failed = [f"{c['on']}:{c['name']} ({c['detail']})" for c in r["prompt_checks"] if c["passed"] is False]
        for arm in ("A", "B"):
            failed += [f"{arm}:{c['name']} ({c['detail']})" for c in r[arm].get("checks", []) if c["passed"] is False]
        for arm in ("A", "B"):
            out = r[arm].get("output") or {}
            if out.get("finish") == "length":
                failed.append(f"{arm} hit max_tokens ({out.get('output_tokens')} tokens, {len(out.get('text') or '')} chars)")
            if r[arm].get("error"):
                failed.append(f"{arm} error {r[arm]['error']}")
        verdict = r["deterministic"] or ("manual" if r["media"] or r.get("manual") else "not graded")
        lines.append(f"- **{r['id']}** [{r['upgrade']['engine']}] {verdict}" + (f": {'; '.join(failed)}" if failed else ""))
    return "\n".join(lines) + "\n"


def regrade(folder: Path, exec_code: bool) -> int:
    """Grade a saved run again with the current graders: same prompts and answers, no model call.
    The first grading is kept in run.original.json."""
    path = folder / "run.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    original = folder / "run.original.json"
    if not original.exists():
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    cases = {c["id"]: c for c in json.loads(CASES.read_text(encoding="utf-8"))["cases"]}
    for row in data["rows"]:
        grade_case(cases[row["id"]], row, exec_code or data["meta"].get("exec_code", False))
    data["summary"] = summarize(data["rows"])
    data["meta"]["regraded"] = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    md = report_md(data["meta"], data["summary"], data["rows"])
    md = md.replace("\n\n", f"\n\nRegraded {data['meta']['regraded']} with the current graders (no new model calls).\n\n", 1)
    (folder / "report.md").write_text(md, encoding="utf-8")
    print(md)
    return 0


async def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default="all", help="comma list of case ids")
    ap.add_argument("--category", choices=["creative", "software", "data"])
    ap.add_argument("--language", choices=["en", "fr"])
    ap.add_argument("--mode", default="quick", choices=["quick", "deep"])
    ap.add_argument("--upgrader", choices=["local", "ai"], help="default: local for a dry run, ai otherwise")
    ap.add_argument("--live", action="store_true", help=f"send both prompts to an NVIDIA model (at most {LIVE_CAP} cases)")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--target-model", default="", help="NVIDIA model for --live (default: the configured one)")
    ap.add_argument("--recorded", type=Path, help="JSON of answers collected by hand in the real target")
    ap.add_argument("--exec-code", action="store_true", help="run the Python asserts in a subprocess (model-written code)")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=RESULTS, help="folder for the results (default: evaluations/results)")
    ap.add_argument("--score", type=Path, help="un-blind a results folder whose scores.csv is filled in")
    ap.add_argument("--regrade", type=Path, help="grade a saved run again with the current graders (no model call)")
    args = ap.parse_args(argv)
    if args.score:
        return score(args.score.resolve())
    if args.regrade:
        return regrade(args.regrade.resolve(), args.exec_code)

    settings = get_settings()
    if settings.engine_paid_fallback:
        print("Refusing to run: UNI_ENGINE_PAID_FALLBACK must stay false.")
        return 2
    upgrader = args.upgrader or ("ai" if (args.live or args.recorded) else "local")
    if upgrader == "ai" and settings.engine_provider not in ("nvidia", "local"):
        print(f"Refusing to run: the engine provider is {settings.engine_provider}; use nvidia or --upgrader local.")
        return 2

    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    if args.cases != "all":
        wanted = args.cases.split(",")
        cases = [c for c in cases if c["id"] in wanted]
    cases = [
        c
        for c in cases
        if (not args.category or c["category"] == args.category) and (not args.language or c["language"] == args.language)
    ]
    target = None
    if args.live:
        if args.limit > LIVE_CAP:
            print(f"Refusing: a live run is capped at {LIVE_CAP} cases (this is not the benchmark).")
            return 2
        cases = [c for c in cases if not is_media(c)][: args.limit]
        target = NvidiaTarget(settings, args.target_model or settings.nvidia_model)
    elif args.recorded:
        target = RecordedTarget(args.recorded.resolve())

    registry = load_registry(settings.skills_dir)
    provider = NullProvider() if upgrader == "local" else build_provider(settings)
    rows = []
    for case in cases:
        up = await upgrade(case, provider, registry, settings, args.mode)
        row = {
            "id": case["id"],
            "category": case["category"],
            "language": case["language"],
            "platform": case.get("platform", "generic"),
            "request": case["prompt"],
            "notes": case.get("notes", ""),
            "manual": case.get("manual", False),
            "media": is_media(case),
            "upgrade": up,
            "A": {"prompt": case["prompt"]},
            "B": {"prompt": up["optimized"]},
        }
        if target is not None and not row["media"]:
            for arm in ("A", "B"):
                if isinstance(target, RecordedTarget):
                    row[arm]["output"] = target.get(case["id"], arm)
                else:
                    try:
                        row[arm]["output"] = await target.answer(row[arm]["prompt"])
                    except Exception as exc:  # recorded as a failure, never retried silently
                        row[arm]["output"] = None
                        row[arm]["error"] = f"{type(exc).__name__}"
        grade_case(case, row, args.exec_code)
        row["info"] = info(row)
        rows.append(row)
        verdict = f"intent_kept={row['intent_kept']} A={row['A']['success']} B={row['B']['success']}"
        print(f"{case['id']:<24} [{up['engine']}] {verdict} ({up['latency_ms']} ms)")

    stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H-%M-%SZ")
    kind = "live" if args.live else ("recorded" if args.recorded else "dry-run")
    folder = args.out.resolve() / f"ab-{stamp}-{kind}"
    folder.mkdir(parents=True, exist_ok=True)
    meta = {
        "stamp": stamp,
        "kind": kind,
        "mode": args.mode,
        "seed": args.seed,
        "exec_code": args.exec_code,
        "upgrader": "local engine (no model)" if upgrader == "local" else f"{settings.engine_provider} ({settings.nvidia_model})",
        "target": "none (dry run)" if target is None else f"{target.label}: {target.model}",
        "target_settings": {"temperature": TARGET_TEMPERATURE, "max_tokens": TARGET_MAX_TOKENS, "system_prompt": None}
        if args.live
        else None,
    }
    summary = summarize(rows)
    (folder / "run.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (folder / "report.md").write_text(report_md(meta, summary, rows), encoding="utf-8")
    sheet, items, key = blind(rows, args.seed)
    if items:
        (folder / "blind.md").write_text(sheet, encoding="utf-8")
        (folder / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
        with (folder / "scores.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(items[0]))
            w.writeheader()
            w.writerows(items)
    print(f"\n{report_md(meta, summary, rows).split('## Cases')[0]}")
    print(f"Written to {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
