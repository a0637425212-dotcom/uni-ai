from types import SimpleNamespace

from app.engine import pipeline
from app.engine.evaluator import CRITERIA
from app.engine.pipeline import resolve_mode, run
from app.engine.providers import Deadline, NullProvider, ProviderError
from app.engine.schemas import OptimizeRequest
from tests.conftest import FakeProvider

PROMPT = "Create an ad for my perfume brand."


def compile_payload(optimized: str, skill_ids: list[str]) -> dict:
    return {
        "intent": {
            "primary_objective": "Create an advertisement for a perfume brand",
            "secondary_objectives": [],
            "domain": "marketing",
            "task_type": "create",
            "complexity": "medium",
            "expected_deliverable": "ad copy",
            "constraints": [],
            "missing_information": ["brand name", "channel"],
            "language": "en",
        },
        "context": {
            "facts": ["Product: perfume"],
            "assumptions": [],
            "preferences": [],
            "constraints": [],
            "missing": ["brand name", "channel"],
        },
        "selected_skill_ids": skill_ids,
        "optimized_prompt": optimized,
        "improvements": [{"category": "context", "description": "Asked for the brand name and channel."}],
        "clarifying_questions": ["What is the brand called?", "Where will the ad run?"],
    }


def eval_payload(score: int) -> dict:
    return {
        "criteria": [{"key": k, "score": score, "explanation": "ok"} for k, _ in CRITERIA],
        "top_issues": ["Name the channel."] if score < 8 else [],
    }


async def test_local_mode_is_labelled_and_preserves_prompt(registry):
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, NullProvider(), 2)).response
    assert res.engine_mode == "local"
    assert res.model is None and res.usage is None
    assert PROMPT in res.optimized
    assert res.evaluation.method == "heuristic"
    assert any("local engine" in w.lower() for w in res.warnings)
    assert "marketing.copywriting" in {s.id for s in res.skills}


async def test_deep_mode_compiles_and_evaluates(registry):
    fake = FakeProvider([compile_payload("Write a perfume ad for Instagram...", ["marketing.copywriting"]), eval_payload(9)])
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="deep"), registry, fake, 2)).response
    assert res.engine_mode == "ai" and res.resolved_mode == "deep"
    assert res.evaluation.method == "model" and res.evaluation.overall == 9
    assert res.refinement_rounds == 0
    assert len(fake.calls) == 2
    assert res.usage.input_tokens == 200
    # One provider, one model: the score is self-assessed, and the response says so.
    assert res.evaluator_model == res.model and pipeline.SELF_SCORED_WARNING in res.warnings
    # User prompt is passed as delimited data, never merged into the system prompt.
    assert "<user_prompt>" in fake.calls[0]["user"] and PROMPT not in fake.calls[0]["system"]


async def test_model_cannot_add_unrouted_skills(registry):
    fake = FakeProvider(
        [compile_payload("x prompt", ["marketing.copywriting", "development.debugging", "evil.skill"]), eval_payload(9)]
    )
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    ids = {s.id for s in res.skills}
    assert "development.debugging" not in ids and "evil.skill" not in ids
    assert "marketing.copywriting" in ids


async def test_refinement_is_bounded(registry):
    payloads = [compile_payload("v0", ["marketing.copywriting"]), eval_payload(4)]
    for i in range(1, 6):
        payloads += [{"optimized_prompt": f"v{i}", "improvements": []}, eval_payload(5)]
    fake = FakeProvider(payloads)
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="deep"), registry, fake, 2)).response
    assert res.refinement_rounds == 2
    assert len(fake.calls) == 2 + 2 * 2


async def test_quick_mode_makes_a_single_call_when_validation_passes(registry):
    fake = FakeProvider([compile_payload("Write an ad for my perfume brand for Instagram.", ["marketing.copywriting"])])
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="quick"), registry, fake, 2)).response
    assert len(fake.calls) == 1 and res.evaluation.method == "heuristic"
    assert res.resolved_mode == "quick" and res.validation.status == "passed" and not res.validation.repair_attempted
    assert res.evaluator_model is None


async def test_auto_is_the_default_and_picks_quick_for_a_simple_prompt(registry):
    fake = FakeProvider([compile_payload("Write an ad for my perfume brand.", [])])
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    assert res.mode == "auto" and res.resolved_mode == "quick" and len(fake.calls) == 1


def test_mode_resolution_including_older_client_values():
    high, medium = SimpleNamespace(complexity="high"), SimpleNamespace(complexity="medium")
    assert resolve_mode("auto", high) == "deep" and resolve_mode("auto", medium) == "quick"
    assert resolve_mode("quick", high) == "quick" and resolve_mode("deep", medium) == "deep"
    assert resolve_mode("professional", medium) == "quick" and resolve_mode("professional", high) == "deep"
    assert resolve_mode("advanced", medium) == "deep"


TRIP = "Plan a 3-day trip to Chefchaouen for my parents, budget 4000 MAD."


async def test_a_dropped_name_triggers_one_repair_that_fixes_it(registry):
    fake = FakeProvider(
        [
            compile_payload("Plan a 3-day trip in northern Morocco for my parents, budget 4000 MAD.", []),
            {"optimized_prompt": "Plan a 3-day trip to Chefchaouen for my parents. Budget: 4000 MAD.", "improvements": []},
        ]
    )
    res = (await run(OptimizeRequest(prompt=TRIP, mode="quick"), registry, fake, 2)).response
    assert len(fake.calls) == 2 and "Chefchaouen" in res.optimized
    assert "Chefchaouen" in fake.calls[1]["user"]  # the repair is told exactly what to keep
    assert res.validation.status == "repaired" and res.validation.repair_attempted
    assert res.validation.fixed == ["entity_missing"]
    assert not [i for i in res.validation.issues if i.severity == "hard"]
    assert pipeline.FAILED_WARNING not in res.warnings


async def test_a_failed_repair_is_reported_never_returned_as_a_success(registry):
    still_bad = "Plan a 3-day trip in northern Morocco for my parents, budget 4000 MAD."
    fake = FakeProvider([compile_payload(still_bad, []), {"optimized_prompt": still_bad, "improvements": []}])
    res = (await run(OptimizeRequest(prompt=TRIP, mode="quick"), registry, fake, 2)).response
    assert len(fake.calls) == 2  # bounded: one repair, never a loop
    assert res.engine_mode == "ai" and res.validation.status == "failed"
    assert any(i.code == "entity_missing" and i.severity == "hard" for i in res.validation.issues)
    assert pipeline.FAILED_WARNING in res.warnings


async def test_a_repair_that_makes_things_worse_is_discarded(registry):
    first = "Plan a 3-day trip in northern Morocco for my parents, budget 4000 MAD."
    worse = "Plan a trip in northern Morocco for my parents."
    fake = FakeProvider([compile_payload(first, []), {"optimized_prompt": worse, "improvements": []}])
    res = (await run(OptimizeRequest(prompt=TRIP, mode="quick"), registry, fake, 2)).response
    assert res.optimized == first and res.validation.status == "failed"


async def test_no_repair_starts_without_time_for_it(registry):
    fake = FakeProvider([compile_payload("Plan a 3-day trip in northern Morocco for my parents, budget 4000 MAD.", [])])
    req = OptimizeRequest(prompt=TRIP, mode="quick")
    res = (await run(req, registry, fake, 2, deadline=Deadline.after(1.0))).response
    assert len(fake.calls) == 1 and res.validation.status == "failed" and not res.validation.repair_attempted
    assert any(pipeline.NO_TIME_TO_REPAIR in w for w in res.warnings)


async def test_a_repair_call_error_keeps_the_first_result_flagged(registry):
    fake = FakeProvider(
        [compile_payload("Plan a 3-day trip in northern Morocco, budget 4000 MAD.", []), ProviderError("timeout", "x")]
    )
    res = (await run(OptimizeRequest(prompt=TRIP, mode="quick"), registry, fake, 2)).response
    assert res.engine_mode == "ai" and res.validation.status == "failed"
    # Regression: an errored repair was reported as "tried one repair"; it never answered.
    assert not res.validation.repair_attempted
    assert any(pipeline.REPAIR_FAILED["timeout"] in w for w in res.warnings)


async def test_deep_refinement_never_trades_a_validated_fact_for_a_score(registry):
    good = "Plan a 3-day trip to Chefchaouen for my parents, budget 4000 MAD."
    fake = FakeProvider(
        [
            compile_payload(good, []),
            eval_payload(5),
            {"optimized_prompt": "Plan a relaxing 3-day trip for my parents, budget 4000 MAD.", "improvements": []},
            eval_payload(10),  # never reached: the candidate lost the town
        ]
    )
    res = (await run(OptimizeRequest(prompt=TRIP, mode="deep"), registry, fake, 2)).response
    assert res.optimized == good and res.validation.status == "passed" and len(fake.calls) == 3


async def test_the_local_engine_does_not_claim_validation(registry):
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="deep"), registry, NullProvider(), 2)).response
    assert res.engine_mode == "local" and res.validation.status == "skipped" and res.evaluator_model is None


async def test_provider_failure_falls_back_honestly(registry):
    fake = FakeProvider([ProviderError("unavailable", "down")])
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    assert res.engine_mode == "local"
    assert any("unavailable" in w for w in res.warnings)


async def test_evaluator_failure_keeps_ai_prompt(registry):
    fake = FakeProvider([compile_payload("AI prompt", ["marketing.copywriting"]), ProviderError("rate_limited", "x")])
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="deep"), registry, fake, 2)).response
    assert res.engine_mode == "ai" and res.optimized == "AI prompt"
    assert res.evaluation.method == "heuristic"


async def test_invented_numbers_are_repaired(registry):
    fake = FakeProvider(
        [
            compile_payload("Write an ad. Our perfume won 37 awards since 1998.", []),
            {"optimized_prompt": "Write an ad for my perfume brand. Ask for the brand's awards.", "improvements": []},
        ]
    )
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    assert "37" in fake.calls[1]["user"] and res.validation.status == "repaired" and "37" not in res.optimized


async def test_invented_numbers_that_stay_are_flagged(registry):
    bad = "Write an ad. Our perfume won 37 awards since 1998."
    fake = FakeProvider([compile_payload(bad, []), {"optimized_prompt": bad, "improvements": []}])
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    assert any("facts you didn't give" in w for w in res.warnings) and res.validation.status == "failed"
    assert any(i.code == "claim_invented" and i.severity == "hard" for i in res.validation.issues)


VIDEO = "Crée une vidéo verticale 9:16 de 10 secondes d'un verre de thé à la menthe versé au ralenti."
LEAKY = VIDEO + " Fournis la vidéo prête à être utilisée, sans plan, sans étapes et sans questions."
CLEAN = VIDEO + " Plan serré, objectif macro, lumière chaude en contre-jour, caméra fixe."


async def test_deep_removes_compiler_notes_even_when_the_score_is_high(registry):
    fake = FakeProvider(
        [compile_payload(LEAKY, []), eval_payload(9), {"optimized_prompt": CLEAN, "improvements": []}, eval_payload(9)]
    )
    res = (await run(OptimizeRequest(prompt=VIDEO, mode="deep"), registry, fake, 2)).response
    assert res.optimized == CLEAN and res.refinement_rounds == 1 and len(fake.calls) == 4
    assert "sans plan" in fake.calls[2]["user"]  # the refinement is told what to remove
    assert not any(i.code == "meta_leakage" for i in res.validation.issues)


async def test_quick_reports_compiler_notes_without_an_extra_call(registry):
    fake = FakeProvider([compile_payload(LEAKY, [])])
    res = (await run(OptimizeRequest(prompt=VIDEO, mode="quick"), registry, fake, 2)).response
    assert len(fake.calls) == 1 and res.validation.status == "passed"
    assert any(i.code == "meta_leakage" and i.severity == "soft" for i in res.validation.issues)


async def test_suggested_settings_are_shown_not_repaired(registry):
    out = VIDEO + " Objectif macro 100mm, 24 fps, 1080p."
    fake = FakeProvider([compile_payload(out, [])])
    res = (await run(OptimizeRequest(prompt=VIDEO, mode="quick"), registry, fake, 2)).response
    assert len(fake.calls) == 1 and res.validation.status == "passed" and res.optimized == out
    assert any(w.startswith("UNI suggested") and "24 fps" in w for w in res.warnings)


async def test_malformed_model_output_falls_back(registry):
    fake = FakeProvider([{"unexpected": True}])
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, fake, 2)).response
    assert res.engine_mode == "local"
