"""Model router: selection, circuit breakers, deadlines, fallback, metrics. No network."""

import asyncio
import json
import time

import pytest

from app.config import Settings
from app.engine import pipeline
from app.engine.model_router import (
    DEFAULT_REGISTRY,
    DEFAULT_SCORES,
    Breaker,
    ModelRouter,
    ModelSpec,
    build_router,
    load_registry,
    load_scores,
)
from app.engine.providers import Deadline, ProviderError, ProviderResult, RouteHint, build_provider
from app.engine.schemas import OptimizeRequest
from tests.test_pipeline import compile_payload, eval_payload

SCHEMA = {"type": "object", "required": ["ok"], "properties": {"ok": {"type": "boolean"}}}
FAKE_KEY = "nvapi-test-0000-not-a-real-key"


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class Model:
    """A scripted model: each item is a dict (answer), a ProviderError, or a float (seconds to hang)."""

    paid = False
    credentials = "api_key"
    configured = True

    def __init__(self, model: str, script=None, *, default=None):
        self.name = "nvidia"
        self.model = model
        self.script = list(script or [])
        self.default = default if default is not None else {"ok": True}
        self.calls = 0
        self.deadlines: list[Deadline | None] = []

    async def generate_json(self, *, system, user, schema, max_tokens=16000, deadline=None, hint=None):
        self.calls += 1
        self.deadlines.append(deadline)
        item = self.script.pop(0) if self.script else self.default
        if isinstance(item, ProviderError):
            raise item
        if isinstance(item, float):
            await asyncio.sleep(item)  # ignores its deadline on purpose
            item = self.default
        return ProviderResult(data=item, input_tokens=10, output_tokens=5, model=self.model, latency_ms=1, provider="nvidia")


def spec(mid: str, **kw) -> ModelSpec:
    return ModelSpec(id=mid, **{"timeout_s": 5.0, "default_latency_ms": 3000, **kw})


def router(specs, models, scores=None, **kw) -> ModelRouter:
    return ModelRouter(specs, {m.model: m for m in models}, scores=scores, **kw)


SCORES = {
    "fast-weak": {"composite": 65, "latency_p50_ms": 800},  # under the 0.80 floor, past the last-resort margin
    "fast-good": {"composite": 89, "latency_p50_ms": 1500},
    "slow-great": {"composite": 91, "latency_p50_ms": 7000},  # within 3 points of fast-good
}


def ids(plan) -> list[str]:
    return [c.spec.id for c in plan]


def three():
    specs = [spec("fast-weak"), spec("fast-good"), spec("slow-great", timeout_s=9.0)]
    models = [Model("fast-weak"), Model("fast-good"), Model("slow-great")]
    return specs, models


# ── scoring ──────────────────────────────────────────────────────────────────


def test_a_fast_model_far_below_the_quality_floor_is_never_picked():
    specs, models = three()
    for complexity in ("low", "medium", "high"):
        assert "fast-weak" not in ids(router(specs, models, SCORES).plan(RouteHint(complexity=complexity)))


def test_a_model_just_under_the_floor_only_comes_last():
    specs, models = three()
    scores = {**SCORES, "fast-weak": {"composite": 75, "latency_p50_ms": 800}}
    for complexity in ("low", "medium", "high"):
        plan = ids(router(specs, models, scores).plan(RouteHint(complexity=complexity)))
        assert plan == ["fast-good", "slow-great", "fast-weak"]


def test_when_every_model_is_under_the_floor_the_best_still_runs_instead_of_the_local_engine():
    # Live quality for Arabic and Darija once dipped to 0.75-0.78 on every interactive model: the plan was
    # empty, so every such request fell back to the local engine with "provider unavailable".
    specs, models = three()
    scores = {
        "fast-weak": {"composite": 75, "latency_p50_ms": 800},
        "fast-good": {"composite": 78, "latency_p50_ms": 1500},
        "slow-great": {"composite": 50, "latency_p50_ms": 7000},  # too far under the floor even as a last resort
    }
    assert ids(router(specs, models, scores).plan(RouteHint(language="ar"))) == ["fast-good", "fast-weak"]


def test_the_fastest_model_within_three_points_of_the_best_goes_first():
    specs, models = three()
    assert ids(router(specs, models, SCORES).plan(RouteHint())) == ["fast-good", "slow-great"]


def test_speed_never_buys_more_than_the_quality_band():
    specs, models = three()
    scores = {**SCORES, "slow-great": {"composite": 95, "latency_p50_ms": 7000}}  # 6 points better
    assert ids(router(specs, models, scores).plan(RouteHint(complexity="low"))) == ["slow-great", "fast-good"]


def test_the_band_and_floor_are_settings():
    specs, models = three()
    scores = {**SCORES, "slow-great": {"composite": 95, "latency_p50_ms": 7000}}
    wide = router(specs, models, scores, quality_band=0.10)
    assert ids(wide.plan(RouteHint()))[0] == "fast-good"
    low_floor = router(specs, models, SCORES, quality_floor=0.60)
    assert ids(low_floor.plan(RouteHint())) == ["fast-good", "slow-great", "fast-weak"]  # eligible, outside the band


def test_language_scores_override_the_overall_score():
    specs, models = three()
    scores = {**SCORES, "fast-good": {"composite": 72, "latency_p50_ms": 1500, "by_lang": {"ary": {"composite": 40}}}}
    plan = router(specs, models, scores).plan(RouteHint(language="ary", complexity="low"))
    assert [c.spec.id for c in plan] == ["slow-great"]


def test_a_low_language_hit_rate_keeps_a_model_out_of_that_language():
    specs, models = three()
    by_lang = {"ar": {"composite": 90, "output_language_ok": 0.75}}
    scores = {**SCORES, "fast-good": {**SCORES["fast-good"], "by_lang": by_lang}}
    r = router(specs, models, scores)
    assert "fast-good" not in ids(r.plan(RouteHint(language="ar")))
    assert "fast-good" in ids(r.plan(RouteHint(language="en")))


def test_a_language_restricted_model_only_serves_its_languages():
    specs = [spec("fast-good", languages=("en", "fr")), spec("slow-great")]
    r = router(specs, [Model("fast-good"), Model("slow-great")], SCORES)
    assert ids(r.plan(RouteHint(language="fr"))) == ["fast-good", "slow-great"]
    for lang in ("ar", "ary"):
        assert ids(r.plan(RouteHint(language=lang))) == ["slow-great"]


def test_the_advanced_pool_follows_the_registry_rank():
    specs = [
        spec("fast-good", advanced=True, advanced_rank=3),
        spec("slow-great", interactive=False, advanced=True, advanced_rank=1),
        spec("fast-weak"),  # interactive only
    ]
    r = router(specs, [Model("fast-good"), Model("slow-great"), Model("fast-weak")], SCORES, deadline_ms=30000)
    deep = RouteHint(extra={"pool": "advanced"})
    assert ids(r.plan(deep)) == ["slow-great", "fast-good"]
    assert "slow-great" not in ids(r.plan(RouteHint()))  # not interactive


def test_exclude_picks_an_independent_evaluator_when_one_exists():
    specs, models = three()
    r = router(specs, models, SCORES)
    evaluate = RouteHint(purpose="evaluate", extra={"exclude": ["fast-good"]})
    assert ids(r.plan(evaluate)) == ["slow-great"]
    alone = router([spec("fast-good")], [Model("fast-good")], SCORES)
    assert ids(alone.plan(evaluate)) == ["fast-good"]  # no other model: same one, and the pipeline says so


def test_the_time_left_drops_models_that_cannot_answer_in_it():
    specs, models = three()
    r = router(specs, models, SCORES)
    assert ids(r.plan(RouteHint(extra={"budget_ms": 3000}))) == ["fast-good"]


def test_one_failure_does_not_push_a_good_model_below_the_floor():
    # Regression: the floor once applied to quality x reliability, so a single timeout (reliability 2/3)
    # removed a model from every plan, and with its breaker still closed nothing ever probed it back.
    r = router([spec("fast-good")], [Model("fast-good")], SCORES)
    r._record_failure("fast-good", ProviderError("timeout", "x"))
    assert r.breakers["fast-good"].state == "closed"
    assert ids(r.plan(RouteHint())) == ["fast-good"]


def test_the_shipped_registry_and_scores_route_as_approved():
    specs = load_registry(DEFAULT_REGISTRY)
    r = router(specs, [Model(s.id) for s in specs], load_scores(DEFAULT_SCORES), deadline_ms=30000)
    bolt, lightning = "nvidia/nemotron-3.5-bolt-e4b", "nvidia/nemotron-3.5-lightning-30b-a3b"
    super_vl, nano = "nvidia/nemotron-3.5-super-vl-120b-a12b", "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning"
    for lang in ("en", "fr"):
        assert ids(r.plan(RouteHint(language=lang)))[:2] == [bolt, lightning]
    for lang in ("ar", "ary"):
        assert ids(r.plan(RouteHint(language=lang))) == [bolt]  # Lightning answered in the wrong language
    for lang in ("en", "fr", "ar"):
        assert ids(r.plan(RouteHint(language=lang, extra={"pool": "advanced"}))) == [super_vl, nano, bolt]
    assert ids(r.plan(RouteHint(language="ary", extra={"pool": "advanced"}))) == [super_vl, bolt]
    routed = {
        c.spec.id
        for lang in ("en", "fr", "ar", "ary")
        for pool in ("interactive", "advanced")
        for c in r.plan(RouteHint(language=lang, extra={"pool": pool}))
    }
    assert routed <= {bolt, lightning, super_vl, nano}  # excluded models never route


def test_models_slower_than_the_deadline_are_left_out():
    specs, models = three()
    r = router(specs, models, {**SCORES, "slow-great": {"composite": 95, "latency_p50_ms": 12000}})
    assert "slow-great" not in [c.spec.id for c in r.plan(RouteHint(complexity="high"))]


def test_unmeasured_models_only_rank_after_measured_ones():
    specs = [spec("new"), spec("fast-good")]
    r = router(specs, [Model("new"), Model("fast-good")], SCORES)
    plan = r.plan(RouteHint())
    assert [c.spec.id for c in plan] == ["fast-good", "new"]
    assert plan[1].quality_source == "unmeasured"


def test_live_quality_moves_the_estimate():
    specs, models = three()
    r = router(specs, models, SCORES)
    before = r.quality(r.specs["fast-good"], "en")[0]
    for _ in range(10):
        r.report_quality("fast-good", 0.2)
    after, source = r.quality(r.specs["fast-good"], "en")
    assert after < before and source == "benchmark+live"


# ── the registry ─────────────────────────────────────────────────────────────


def test_registry_keeps_kimi_out_of_interactive_use():
    specs = {s.id: s for s in load_registry(DEFAULT_REGISTRY)}
    kimi = specs["moonshotai/kimi-k3.1-pro"]
    assert not kimi.interactive and kimi.excluded_reason
    assert specs["nvidia/nemotron-3.5-bolt-e4b"].interactive


def test_excluded_models_are_never_routed_even_if_they_score_best():
    specs = [spec("kimi", interactive=False, excluded_reason="unresponsive"), spec("fast-good")]
    r = router(specs, [Model("kimi"), Model("fast-good")], {**SCORES, "kimi": {"composite": 99, "latency_p50_ms": 500}})
    assert [c.spec.id for c in r.plan(RouteHint(complexity="high"))] == ["fast-good"]


# ── circuit breaker ──────────────────────────────────────────────────────────


def test_breaker_opens_cools_down_and_doubles():
    clock = Clock()
    b = Breaker(threshold=2, cooldown_s=60, max_cooldown_s=200, clock=clock)
    b.failure()
    assert b.state == "closed" and b.available()
    b.failure()
    assert b.state == "open" and not b.available()
    clock.now += 61
    assert b.available() and b.acquire() and b.state == "half_open"
    assert not b.acquire()  # one trial at a time
    b.failure()
    assert b.state == "open" and b.cooldown == 120
    clock.now += 121
    assert b.acquire()
    b.failure()
    assert b.cooldown == 200  # capped
    clock.now += 201
    assert b.acquire()
    b.success()
    assert b.state == "closed" and b.cooldown == 60 and b.failures == 0


async def test_unresponsive_model_is_skipped_once_its_breaker_opens():
    clock = Clock()
    specs = [spec("fast-good"), spec("slow-great")]
    flaky = Model("fast-good", default=ProviderError("timeout", "slow"))
    backup = Model("slow-great")
    # An unmeasured backup ranks after every measured model, so the flaky one stays first.
    r = router(specs, [flaky, backup], {"fast-good": SCORES["fast-good"]}, clock=clock)
    for _ in range(2):
        out = await r.generate_json(system="s", user="u", schema=SCHEMA, deadline=Deadline.after(10))
        assert out.model == "slow-great"
    assert r.breakers["fast-good"].state == "open"
    await r.generate_json(system="s", user="u", schema=SCHEMA, deadline=Deadline.after(10))
    assert flaky.calls == 2  # not tried while open
    # After the cooldown the prober sends the half-open trial; a success brings the model back.
    clock.now += 61
    flaky.default = {"ok": True}
    assert (await r.probe_once())["fast-good"].startswith("ok")
    assert r.breakers["fast-good"].state == "closed"
    assert "fast-good" in [c.spec.id for c in r.plan(RouteHint())]


async def test_a_failing_model_drops_down_the_ranking():
    specs = [spec("fast-good"), spec("slow-great")]
    r = router(specs, [Model("fast-good", [ProviderError("timeout", "x")]), Model("slow-great")], SCORES)
    assert r.plan(RouteHint())[0].spec.id == "fast-good"
    await r.generate_json(system="s", user="u", schema=SCHEMA)
    assert r.plan(RouteHint())[0].spec.id == "slow-great"


async def test_bad_output_lowers_reliability_but_does_not_open_the_breaker():
    specs = [spec("fast-good"), spec("slow-great")]
    bad = Model("fast-good", default=ProviderError("invalid_output", "junk"))
    r = router(specs, [bad, Model("slow-great")], SCORES)
    for _ in range(3):
        await r.generate_json(system="s", user="u", schema=SCHEMA)
    assert r.breakers["fast-good"].state == "closed"
    assert r.stats["fast-good"].reliability < 1.0


# ── deadlines and fallback ───────────────────────────────────────────────────


async def test_a_hanging_model_cannot_overrun_the_deadline():
    specs = [spec("fast-good", timeout_s=0.3), spec("slow-great", timeout_s=0.3)]
    r = router(specs, [Model("fast-good", [5.0]), Model("slow-great", [5.0])], SCORES)
    started = time.monotonic()
    with pytest.raises(ProviderError) as info:
        await r.generate_json(system="s", user="u", schema=SCHEMA, deadline=Deadline.after(1.0))
    assert time.monotonic() - started < 1.2
    assert info.value.kind == "timeout"


async def test_fallback_model_gets_the_time_that_is_left():
    specs = [spec("fast-good", timeout_s=0.3), spec("slow-great", timeout_s=5.0)]
    slow_first = Model("fast-good", [5.0])
    second = Model("slow-great")
    r = router(specs, [slow_first, second], {**SCORES, "slow-great": {"composite": 85, "latency_p50_ms": 4000}})
    out = await r.generate_json(system="s", user="u", schema=SCHEMA, deadline=Deadline.after(2.0))
    assert out.model == "slow-great"
    assert second.deadlines[0] is not None and second.deadlines[0].remaining() < 2.0


async def test_results_carry_the_registry_id_not_the_served_name():
    # Regression: NVIDIA serves Super-VL as "private/nvidia/nemotron-3.5-super-...", so excluding the compiler
    # by the returned name never matched and Deep's "independent" evaluator was the same model.
    served = Model("slow-great")
    served.model = "private/slow-great-served"
    r = router([spec("slow-great")], [served], SCORES)
    r.providers = {"slow-great": served}
    out = await r.generate_json(system="s", user="u", schema=SCHEMA)
    assert out.model == "slow-great" and out.served_model == "private/slow-great-served"


async def test_a_refusal_is_not_retried_on_other_models():
    specs = [spec("fast-good"), spec("slow-great")]
    other = Model("slow-great")
    r = router(specs, [Model("fast-good", [ProviderError("refused", "no")]), other], SCORES)
    with pytest.raises(ProviderError) as info:
        await r.generate_json(system="s", user="u", schema=SCHEMA)
    assert info.value.kind == "refused" and other.calls == 0


async def test_no_healthy_model_means_the_labelled_local_engine(registry):
    specs = [spec("fast-good", timeout_s=0.2)]
    r = router(specs, [Model("fast-good", default=ProviderError("unavailable", "down"))], SCORES)
    req = OptimizeRequest(prompt="Write a launch email for our new budgeting app for students.", mode="professional")
    res = (await pipeline.run(req, registry, r, 0, deadline=Deadline.after(2))).response
    assert res.engine_mode == "local" and res.model is None
    assert any("local engine" in w for w in res.warnings)
    # The breaker opens after two failures; the next request goes straight to local, no call made.
    await pipeline.run(req, registry, r, 0, deadline=Deadline.after(2))
    calls = r.providers["fast-good"].calls
    res = (await pipeline.run(req, registry, r, 0, deadline=Deadline.after(2))).response
    assert r.providers["fast-good"].calls == calls and res.engine_mode == "local"


async def test_pipeline_skips_the_ai_quality_check_when_the_target_is_short(registry):
    prompt = "Write a launch email for our new budgeting app for students."
    payload = compile_payload("Write a friendly launch email for our budgeting app for students.", ["marketing.copywriting"])
    model = Model("fast-good", [payload, eval_payload(9)])
    r = router([spec("fast-good", advanced=True)], [model], SCORES)
    req = OptimizeRequest(prompt=prompt, mode="deep")
    res = (await pipeline.run(req, registry, r, 2, deadline=Deadline.after(10), target=Deadline.after(1.0))).response
    assert res.engine_mode == "ai" and model.calls == 1
    assert pipeline.TIME_LIMIT_WARNING in res.warnings
    assert res.evaluation.method == "heuristic"
    assert r.stats["fast-good"].quality_n == 1  # rule-based feedback reached the router


async def test_pipeline_passes_language_and_complexity_to_the_router(registry):
    seen = []

    class Spy(Model):
        async def generate_json(self, **kw):
            seen.append(kw["hint"])
            return await super().generate_json(**kw)

    payload = compile_payload("Rédige une annonce Instagram pour mon café à Rabat.", [])
    r = router([spec("fast-good")], [Spy("fast-good", [payload])], SCORES)
    req = OptimizeRequest(prompt="Écris une annonce Instagram pour mon café à Rabat", mode="quick")
    await pipeline.run(req, registry, r, 0, deadline=Deadline.after(10))
    assert seen[0].purpose == "compile" and seen[0].language == "fr" and seen[0].complexity in {"low", "medium", "high"}
    assert seen[0].extra["pool"] == "interactive" and 0 < seen[0].extra["budget_ms"] <= 10000


async def test_deep_mode_scores_with_a_different_model(registry):
    prompt = "Write a launch email for our new budgeting app for students."
    payload = compile_payload("Write a friendly launch email for our budgeting app for students.", ["marketing.copywriting"])
    writer = Model("slow-great", [payload])
    judge = Model("fast-good", [eval_payload(9)])
    specs = [
        spec("slow-great", interactive=False, advanced=True, advanced_rank=1),
        spec("fast-good", advanced=True, advanced_rank=2),
    ]
    r = router(specs, [writer, judge], SCORES, deadline_ms=30000)
    req = OptimizeRequest(prompt=prompt, mode="deep")
    res = (await pipeline.run(req, registry, r, 0, deadline=Deadline.after(30), target=Deadline.after(25))).response
    assert res.resolved_mode == "deep" and res.model == "slow-great" and res.evaluator_model == "fast-good"
    assert res.evaluation.method == "model" and pipeline.SELF_SCORED_WARNING not in res.warnings
    assert res.validation.status == "passed"


# ── probing, persistence, status ─────────────────────────────────────────────


async def test_probe_measures_excluded_models_without_routing_them():
    specs = [spec("kimi", interactive=False, excluded_reason="unresponsive"), spec("fast-good")]
    kimi = Model("kimi", [ProviderError("timeout", "slow")])
    r = router(specs, [kimi, Model("fast-good")], SCORES)
    assert (await r.probe_once())["kimi"] == "timeout"
    assert kimi.calls == 1 and r.stats["kimi"].probes[-1][0] is False
    assert (await r.probe_once())["kimi"].startswith("ok")
    assert "kimi" not in [c.spec.id for c in r.plan(RouteHint())]


async def test_probe_closes_a_recovered_breaker():
    clock = Clock()
    model = Model("fast-good", [ProviderError("timeout", "x"), ProviderError("timeout", "x")])
    r = router([spec("fast-good")], [model], SCORES, clock=clock)
    for _ in range(2):
        with pytest.raises(ProviderError):
            await r.generate_json(system="s", user="u", schema=SCHEMA)
    assert r.breakers["fast-good"].state == "open"
    assert await r.probe_once() == {}  # still cooling down
    clock.now += 61
    assert (await r.probe_once())["fast-good"].startswith("ok")
    assert r.breakers["fast-good"].state == "closed"


async def test_metrics_survive_a_restart(tmp_path):
    path = tmp_path / "metrics.json"
    specs, models = three()
    r = router(specs, models, SCORES, metrics_path=path)
    for _ in range(3):
        await r.generate_json(system="s", user="u", schema=SCHEMA, hint=RouteHint(complexity="low"))
    r.report_quality("fast-good", 0.9)
    await r.aclose()
    again = router(*three(), SCORES, metrics_path=path)
    assert len(again.stats["fast-good"].latencies) == 3 and again.stats["fast-good"].quality_n == 1


def test_unreadable_metrics_are_ignored(tmp_path):
    path = tmp_path / "metrics.json"
    path.write_text("{not json", encoding="utf-8")
    specs, models = three()
    assert router(specs, models, SCORES, metrics_path=path).stats["fast-good"].quality_n == 0


def _settings(monkeypatch, tmp_path, **env) -> Settings:
    for k in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY", "UNI_NVIDIA_API_KEY", "UNI_ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    env = {
        "UNI_ENGINE_PROVIDER": "nvidia",
        "NVIDIA_API_KEY": FAKE_KEY,
        "UNI_ROUTER_METRICS_PATH": str(tmp_path / "m.json"),
        **env,
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return Settings(_env_file=None)


def test_routing_is_the_nvidia_default_and_stays_free(monkeypatch, tmp_path):
    p = build_provider(_settings(monkeypatch, tmp_path, ANTHROPIC_API_KEY="sk-ant-test"))
    assert isinstance(p, ModelRouter) and not p.paid and p.configured
    assert "moonshotai/kimi-k3.1-pro" in p.specs and all(not getattr(m, "paid", True) for m in p.providers.values())
    # Each model gets its registry settings and no SDK retries (the router fails over instead).
    bolt = p.providers["nvidia/nemotron-3.5-bolt-e4b"]
    assert bolt._client.max_retries == 0
    assert bolt._extra_body == {"chat_template_kwargs": {"enable_thinking": False}}


def test_router_models_setting_limits_the_pool(monkeypatch, tmp_path):
    s = _settings(monkeypatch, tmp_path, UNI_ROUTER_MODELS='["nvidia/nemotron-3.5-bolt-e4b"]')
    assert list(build_router(s).specs) == ["nvidia/nemotron-3.5-bolt-e4b"]


def test_status_never_contains_the_key(monkeypatch, tmp_path):
    r = build_router(_settings(monkeypatch, tmp_path))
    text = json.dumps(r.status())
    assert FAKE_KEY not in text and "nvapi" not in text
    kimi = next(m for m in r.status()["models"] if m["id"] == "moonshotai/kimi-k3.1-pro")
    assert kimi["interactive"] is False and kimi["excluded_reason"]


async def test_engine_health_endpoint(app, client):
    specs, models = three()
    app.state.provider = router(specs, models, SCORES)
    body = (await client.get("/health/engine")).json()
    assert body["routing"] == "auto" and {m["id"] for m in body["models"]} == {"fast-weak", "fast-good", "slow-great"}
    health = (await client.get("/health")).json()
    assert health["engine"]["routing"] == "auto"
