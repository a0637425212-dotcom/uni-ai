"""The provider benchmark's scoring logic (evaluations/benchmark_providers.py), checked without network."""

import importlib.util
import json
from pathlib import Path

from tests.conftest import FakeProvider
from tests.test_pipeline import eval_payload

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("benchmark_providers", ROOT / "evaluations" / "benchmark_providers.py")
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)

CASES = json.loads((ROOT / "evaluations" / "cases_multilingual.json").read_text(encoding="utf-8"))["cases"]


def test_cases_cover_four_languages_and_known_skills(registry):
    assert {c["lang"] for c in CASES} == {"en", "fr", "ar", "ary"}
    ids = {s.id for s in registry}
    for c in CASES:
        assert set(c["expect_skills"]) <= ids, c["id"]
        assert c["must_keep"], c["id"]


def test_language_and_digit_normalization():
    assert bench.norm("١٥ مايو") == bench.norm("15 مايو")
    assert bench.lang_ok("ary", "ar") and bench.lang_ok("ary", "ary") and not bench.lang_ok("ary", "en")
    assert bench.norm_lang("fr-FR") == "fr" and bench.norm_lang("Darija") == "ary"


async def test_bench_case_scores_an_ai_result(registry):
    case = next(c for c in CASES if c["id"] == "fr-ad")
    payload = {
        "intent": {
            "primary_objective": "Publicité Instagram",
            "domain": "marketing",
            "task_type": "create",
            "complexity": "low",
            "expected_deliverable": "texte publicitaire",
            "language": "fr",
        },
        "context": {"facts": ["Marrakech"], "missing": []},
        "selected_skill_ids": ["marketing.copywriting", "marketing.advertising-strategy"],
        "optimized_prompt": "Rédige une publicité Instagram chaleureuse pour un restaurant à Marrakech qui ouvre le 3 mars. "
        "Maximum 60 mots, avec un seul appel à l'action. Ajoute 25 % de réduction.",
        "improvements": [],
        "clarifying_questions": [],
    }
    r = await bench.bench_case(case, FakeProvider([payload, eval_payload(8)]), registry, 0)
    assert r["ai_ok"] and r["keep"] == 1.0 and r["out_lang"] and r["intent_lang"]
    assert r["skill_r"] == 1.0
    assert r["invented"] == 1  # "25" wasn't in the original
    assert r["calls"] == 2 and r["input_tokens"] == 200
    assert 0 < bench.composite(r) < 100
