"""Router regression on two sets.

- cases_multilingual.json: the benchmark set. Its gaps were fixed by widening keywords, so passing it is
  not independent evidence, only a guard against regressions.
- cases_routing_holdout.json: written after those fixes with new wording, including prompts that must NOT
  trigger a skill (a member count must not look like an HTTP 500, shopping must not look like market research).
"""

import json
from pathlib import Path

import pytest

from app.engine.intent import analyze
from app.engine.router import route

EVAL = Path(__file__).resolve().parents[3] / "evaluations"
BENCH = json.loads((EVAL / "cases_multilingual.json").read_text(encoding="utf-8"))["cases"]
HOLDOUT = json.loads((EVAL / "cases_routing_holdout.json").read_text(encoding="utf-8"))["cases"]


def routed(registry, prompt: str) -> set[str]:
    return {r.skill.id for r in route(registry, prompt, analyze(prompt), "professional")}


@pytest.mark.parametrize("case", BENCH, ids=[c["id"] for c in BENCH])
def test_benchmark_expected_skills_are_routed(registry, case):
    assert set(case["expect_skills"]) <= routed(registry, case["prompt"])


@pytest.mark.parametrize("case", HOLDOUT, ids=[c["id"] for c in HOLDOUT])
def test_holdout_routing(registry, case):
    got = routed(registry, case["prompt"])
    assert set(case["expect"]) <= got
    assert not set(case["forbid"]) & got


def test_the_holdout_covers_every_language():
    assert {c["lang"] for c in HOLDOUT} >= {"en", "fr", "ar", "ary"}
