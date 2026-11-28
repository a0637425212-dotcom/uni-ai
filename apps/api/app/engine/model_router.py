"""Model router: picks a model per request, watches model health and fails over within the deadline.

Inputs
  - capability registry (models.json): what each model is, its tier, limits and whether it may serve
    real-time requests at all;
  - measured scores (model_scores.json, written by the benchmark): quality per language and latency;
  - live metrics (latency ring buffer, success rate, a rule-based quality average), persisted to disk.

Selection (`plan`), per request:
  1. Pool: interactive models for Quick optimization, advanced models for Deep optimization.
  2. Keep models that are configured, serve this purpose and language, have a closed (or ready)
     breaker, and whose expected latency fits the time left.
  3. Quality gate, per language: the measured quality for the prompt's language must reach the floor
     (0.80), and the measured share of answers in the right language must reach 90%. Speed alone
     never qualifies a model.
  4. Interactive: the quality band. Among models within 3 points of the best eligible quality, the
     fastest goes first; the others follow by quality. Advanced: by the registry's advanced rank, then
     quality.
  Unmeasured models are only a last resort, after every measured one.

Execution (`generate_json`): try the ranked models in order, each attempt capped by its own timeout and
by the request deadline; a failure trips that model's breaker after `threshold` consecutive failures.
When nothing is left, the error goes up and the pipeline answers with the labelled local engine.

The router never adds a paid model: it routes between the free providers it was built with.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import statistics
import time
from collections import deque
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from app.engine.providers import Deadline, LLMProvider, ProviderError, ProviderResult, RouteHint, within

log = logging.getLogger("uni.engine.router")

ENGINE_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY = ENGINE_DIR / "models.json"
DEFAULT_SCORES = ENGINE_DIR / "model_scores.json"

# Health failures: these open the breaker. invalid_output and bad_request only lower reliability.
_HEALTH_KINDS = {"timeout", "unavailable", "rate_limited", "auth"}
_PROBE_SCHEMA = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}


@dataclass
class ModelSpec:
    id: str
    provider: str = "nvidia"
    family: str = ""
    tier: str = "balanced"
    interactive: bool = True  # may serve Quick (real-time) optimization
    advanced: bool = False  # may serve Deep optimization
    advanced_rank: int = 99  # order in the Deep pool (1 first)
    languages: tuple[str, ...] = ()  # empty = every language; else only these (en, fr, ar, ary)
    excluded_reason: str = ""
    reasoning_effort: str | None = None
    extra_body: dict[str, Any] | None = None
    max_tokens: int | None = None
    timeout_s: float = 8.0
    default_latency_ms: int = 5000
    purposes: tuple[str, ...] = ("compile", "evaluate", "refine")
    notes: str = ""

    @property
    def routable(self) -> bool:
        return self.interactive or self.advanced

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ModelSpec:
        known = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        for key in ("purposes", "languages"):
            if key in known:
                known[key] = tuple(known[key])
        return cls(**known)


def load_registry(path: Path = DEFAULT_REGISTRY) -> list[ModelSpec]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [ModelSpec.from_dict(m) for m in data["models"]]


def load_scores(path: Path = DEFAULT_SCORES) -> dict[str, Any]:
    """Measured benchmark scores, or {} when the benchmark hasn't been run."""
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("models", {})
    except (OSError, ValueError):
        return {}


class Breaker:
    """closed → (threshold consecutive failures) → open → (cooldown) → half-open → one trial request.
    A failed trial reopens with a doubled cooldown, up to max_cooldown."""

    def __init__(self, threshold: int = 2, cooldown_s: float = 60.0, max_cooldown_s: float = 900.0, clock=time.monotonic):
        self.threshold = threshold
        self.base_cooldown = cooldown_s
        self.max_cooldown = max_cooldown_s
        self.cooldown = cooldown_s
        self.clock = clock
        self.state = "closed"
        self.failures = 0
        self.opened_at = 0.0
        self.trial_in_flight = False

    def available(self) -> bool:
        """Could a request go through now (without claiming the half-open trial)?"""
        if self.state == "closed":
            return True
        if self.state == "open":
            return self.clock() - self.opened_at >= self.cooldown
        return not self.trial_in_flight

    def acquire(self) -> bool:
        if self.state == "closed":
            return True
        if self.state == "open" and self.clock() - self.opened_at >= self.cooldown:
            self.state = "half_open"
        if self.state == "half_open" and not self.trial_in_flight:
            self.trial_in_flight = True
            return True
        return False

    def success(self) -> None:
        self.state, self.failures, self.cooldown, self.trial_in_flight = "closed", 0, self.base_cooldown, False

    def failure(self) -> None:
        self.failures += 1
        if self.state == "half_open":
            self.cooldown = min(self.cooldown * 2, self.max_cooldown)
            self._open()
        elif self.failures >= self.threshold:
            self._open()

    def release(self) -> None:
        """An attempt ended without a health verdict (e.g. invalid output): free the trial slot."""
        self.trial_in_flight = False

    def _open(self) -> None:
        self.state, self.opened_at, self.trial_in_flight = "open", self.clock(), False

    def snapshot(self) -> dict[str, Any]:
        left = max(0.0, self.cooldown - (self.clock() - self.opened_at)) if self.state == "open" else 0.0
        return {"state": self.state, "consecutive_failures": self.failures, "retry_in_s": round(left)}


@dataclass
class ModelStats:
    latencies: deque = field(default_factory=lambda: deque(maxlen=50))
    outcomes: deque = field(default_factory=lambda: deque(maxlen=20))  # True = success
    quality_sum: float = 0.0
    quality_n: int = 0
    last_error: str = ""
    probes: deque = field(default_factory=lambda: deque(maxlen=10))  # (ok, latency_ms)

    def p(self, q: float) -> int | None:
        if not self.latencies:
            return None
        ordered = sorted(self.latencies)
        return int(ordered[min(len(ordered) - 1, int(q * len(ordered)))])

    @property
    def reliability(self) -> float:
        n = len(self.outcomes)
        return (sum(self.outcomes) + 2) / (n + 2)  # smoothed: two virtual successes

    def to_dict(self) -> dict[str, Any]:
        return {
            "latencies": list(self.latencies),
            "outcomes": [int(o) for o in self.outcomes],
            "quality_sum": round(self.quality_sum, 4),
            "quality_n": self.quality_n,
            "last_error": self.last_error,
            "probes": [list(p) for p in self.probes],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ModelStats:
        s = cls()
        s.latencies.extend(d.get("latencies", []))
        s.outcomes.extend(bool(o) for o in d.get("outcomes", []))
        s.quality_sum = float(d.get("quality_sum", 0.0))
        s.quality_n = int(d.get("quality_n", 0))
        s.last_error = str(d.get("last_error", ""))
        s.probes.extend(tuple(p) for p in d.get("probes", []))
        return s


@dataclass
class Candidate:
    spec: ModelSpec
    utility: float  # quality × reliability: what the band compares
    quality: float
    quality_source: str  # benchmark | live | unmeasured
    expected_ms: int


class ModelRouter:
    """An LLMProvider that routes each request to the best healthy model."""

    def __init__(
        self,
        specs: list[ModelSpec],
        providers: dict[str, LLMProvider],
        *,
        scores: dict[str, Any] | None = None,
        quality_floor: float = 0.80,
        quality_band: float = 0.03,
        last_resort_margin: float = 0.10,
        min_language_ok: float = 0.90,
        deadline_ms: int = 10000,
        breaker_threshold: int = 2,
        breaker_cooldown_s: float = 60.0,
        breaker_max_cooldown_s: float = 900.0,
        metrics_path: Path | None = None,
        clock=time.monotonic,
    ):
        self.name = specs[0].provider if specs else "router"
        self.specs = {s.id: s for s in specs}
        self.providers = providers
        self.scores = scores or {}
        self.quality_floor = quality_floor
        self.quality_band = quality_band
        self.last_resort_margin = last_resort_margin  # how far under the floor a model may still be a last resort
        self.min_language_ok = min_language_ok
        self.deadline_ms = deadline_ms
        self.clock = clock
        self.metrics_path = metrics_path
        self.breakers = {s.id: Breaker(breaker_threshold, breaker_cooldown_s, breaker_max_cooldown_s, clock=clock) for s in specs}
        self.stats = {s.id: ModelStats() for s in specs}
        self.paid = any(getattr(p, "paid", False) for p in providers.values())
        self._dirty = 0
        self._prober: asyncio.Task | None = None
        self.load_metrics()

    # ── LLMProvider surface ───────────────────────────────────────────────────
    @property
    def configured(self) -> bool:
        return any(self._usable(s) for s in self.specs.values())

    @property
    def credentials(self) -> str:
        return "api_key" if any(getattr(p, "credentials", "none") != "none" for p in self.providers.values()) else "none"

    @property
    def model(self) -> str | None:
        plan = self.plan(RouteHint())
        return plan[0].spec.id if plan else None

    def _usable(self, spec: ModelSpec) -> bool:
        p = self.providers.get(spec.id)
        return p is not None and p.configured

    # ── scoring ───────────────────────────────────────────────────────────────
    def quality(self, spec: ModelSpec, language: str) -> tuple[float, str]:
        measured = self.scores.get(spec.id)
        prior: float | None = None
        if measured:
            by_lang = measured.get("by_lang", {}).get(language) or {}
            value = by_lang.get("composite", measured.get("composite"))
            prior = None if value is None else float(value) / 100
        stats = self.stats[spec.id]
        if prior is None and stats.quality_n == 0:
            return self.quality_floor, "unmeasured"
        if stats.quality_n == 0:
            return prior, "benchmark"  # type: ignore[return-value]
        live = stats.quality_sum / stats.quality_n
        if prior is None:
            return live, "live"
        k = 10  # the benchmark counts like ten live requests
        return (prior * k + live * stats.quality_n) / (k + stats.quality_n), "benchmark+live"

    def expected_ms(self, spec: ModelSpec, purpose: str = "compile") -> int:
        stats = self.stats[spec.id]
        if len(stats.latencies) >= 3:
            return stats.p(0.5) or spec.default_latency_ms
        measured = self.scores.get(spec.id, {})
        value = measured.get("evaluate_p50_ms") if purpose == "evaluate" else None
        value = value or measured.get("latency_p50_ms")
        return int(value) if value else spec.default_latency_ms

    def language_ok_rate(self, spec: ModelSpec, language: str) -> float | None:
        """Measured share of answers written in the prompt's language, if the benchmark has it."""
        value = self.scores.get(spec.id, {}).get("by_lang", {}).get(language, {}).get("output_language_ok")
        return None if value is None else float(value)

    def _eligible(self, spec: ModelSpec, hint: RouteHint, pool: str) -> bool:
        in_pool = spec.advanced if pool == "advanced" else spec.interactive
        if not in_pool or hint.purpose not in spec.purposes or not self._usable(spec):
            return False
        if spec.languages and hint.language not in spec.languages:
            return False
        rate = self.language_ok_rate(spec, hint.language)
        return rate is None or rate >= self.min_language_ok

    def plan(self, hint: RouteHint | None = None) -> list[Candidate]:
        """Ordered models to try. hint.extra may carry pool ("interactive" | "advanced"),
        budget_ms (time left) and exclude (model ids to avoid, e.g. the compiler when evaluating)."""
        hint = hint or RouteHint()
        pool = hint.extra.get("pool", "interactive")
        budget_ms = hint.extra.get("budget_ms") or self.deadline_ms
        measured: list[Candidate] = []
        unmeasured: list[Candidate] = []
        below: list[Candidate] = []  # measured under the floor: last resort, still better than no model at all
        for spec in self.specs.values():
            if not self._eligible(spec, hint, pool) or not self.breakers[spec.id].available():
                continue
            exp = self.expected_ms(spec, hint.purpose)
            if exp > budget_ms:
                continue
            q, source = self.quality(spec, hint.language)
            score = q * self.stats[spec.id].reliability
            cand = Candidate(spec, round(score, 4), round(q, 3), source, exp)
            if source == "unmeasured":
                unmeasured.append(cand)
            elif q >= self.quality_floor:  # the floor is on measured quality; reliability only orders
                measured.append(cand)
            elif q >= round(self.quality_floor - self.last_resort_margin, 6):
                below.append(cand)
        if pool == "advanced":
            measured.sort(key=lambda c: (c.spec.advanced_rank, -c.utility))
        elif measured:
            best = max(c.utility for c in measured)
            band = sorted((c for c in measured if c.utility >= best - self.quality_band), key=lambda c: c.expected_ms)
            rest = sorted((c for c in measured if c.utility < best - self.quality_band), key=lambda c: -c.utility)
            measured = band + rest
        unmeasured.sort(key=lambda c: c.spec.advanced_rank if pool == "advanced" else c.expected_ms)
        # Without the last resort, a language whose every model scores under the floor (live quality for
        # Arabic and Darija once dipped to 0.75-0.78) got no candidate and fell back to the local engine.
        out = measured + unmeasured + sorted(below, key=lambda c: -c.utility)
        avoid = set(hint.extra.get("exclude") or ())
        if avoid and any(c.spec.id not in avoid for c in out):
            out = [c for c in out if c.spec.id not in avoid]  # e.g. an independent evaluator
        return out

    # ── execution ─────────────────────────────────────────────────────────────
    async def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        max_tokens: int = 16000,
        deadline: Deadline | None = None,
        hint: RouteHint | None = None,
    ) -> ProviderResult:
        deadline = deadline or Deadline.after(self.deadline_ms / 1000)
        candidates = self.plan(hint)
        if not candidates:
            raise ProviderError("unavailable", "No healthy AI model is available.")
        last: ProviderError | None = None
        for c in candidates:
            if deadline.remaining() < 0.5:
                raise last if last and last.kind == "timeout" else ProviderError("timeout", "No time left for another model.")
            breaker = self.breakers[c.spec.id]
            if not breaker.acquire():
                continue
            attempt = deadline.capped(c.spec.timeout_s)
            started = time.perf_counter()
            try:
                result = await within(
                    attempt,
                    self.providers[c.spec.id].generate_json(
                        system=system, user=user, schema=schema, max_tokens=max_tokens, deadline=attempt, hint=hint
                    ),
                    margin=0.0,
                )
            except ProviderError as exc:
                self._record_failure(c.spec.id, exc)
                if exc.kind == "refused":  # the prompt, not the model: don't shop it around
                    raise
                last = exc
                log.warning("model %s failed (%s); trying the next one", c.spec.id, exc.kind)
                continue
            self._record_success(c.spec.id, int((time.perf_counter() - started) * 1000))
            # Report the registry id: it is what feedback, exclusion and the UI key on. The endpoint may
            # serve a model under another name (Super-VL answers as "private/nvidia/nemotron-3.5-super-...").
            served = result.served_model or (result.model if result.model != c.spec.id else "")
            return replace(result, model=c.spec.id, served_model=served)
        raise last or ProviderError("unavailable", "No healthy AI model is available.")

    def report_quality(self, model: str, score: float) -> None:
        """Rule-based quality of a delivered answer (0..1), from the pipeline."""
        stats = self.stats.get(model)
        if stats is None:
            return
        stats.quality_sum += max(0.0, min(1.0, score))
        stats.quality_n += 1
        self._touch()

    def _record_success(self, model: str, latency_ms: int) -> None:
        self.breakers[model].success()
        stats = self.stats[model]
        stats.latencies.append(latency_ms)
        stats.outcomes.append(True)
        self._touch()

    def _record_failure(self, model: str, exc: ProviderError) -> None:
        stats = self.stats[model]
        stats.last_error = exc.kind
        if exc.kind == "refused":
            self.breakers[model].release()
            return
        stats.outcomes.append(False)
        if exc.kind in _HEALTH_KINDS:
            self.breakers[model].failure()
        else:
            self.breakers[model].release()
        self._touch()

    # ── health probing ────────────────────────────────────────────────────────
    async def probe_once(self) -> dict[str, str]:
        """Send a tiny request to models whose breaker is ready for a trial and to models kept out of
        interactive use, so their health is measured without a user waiting on them."""
        results: dict[str, str] = {}
        for spec in self.specs.values():
            if not self._usable(spec):
                continue
            breaker = self.breakers[spec.id]
            due = (not spec.routable) or (breaker.state != "closed" and breaker.available())
            if not due:
                continue
            if spec.routable and not breaker.acquire():
                continue
            started = time.perf_counter()
            try:
                await self.providers[spec.id].generate_json(
                    system="Health check.",
                    user='Reply with {"ok": true}.',
                    schema=_PROBE_SCHEMA,
                    max_tokens=64,
                    deadline=Deadline.after(min(spec.timeout_s, self.deadline_ms / 1000)),
                    hint=RouteHint(purpose="probe"),
                )
            except ProviderError as exc:
                ms = int((time.perf_counter() - started) * 1000)
                self.stats[spec.id].probes.append((False, ms))
                if spec.routable:
                    self._record_failure(spec.id, exc)
                results[spec.id] = exc.kind
                continue
            ms = int((time.perf_counter() - started) * 1000)
            self.stats[spec.id].probes.append((True, ms))
            if spec.routable:
                self._record_success(spec.id, ms)
            results[spec.id] = f"ok {ms} ms"
        self._touch(force=True)
        return results

    def start_prober(self, interval_s: float) -> None:
        if interval_s <= 0 or self._prober is not None:
            return

        async def loop() -> None:
            while True:
                await asyncio.sleep(interval_s)
                try:
                    await self.probe_once()
                except Exception:  # never let the prober die silently
                    log.exception("router probe failed")

        self._prober = asyncio.create_task(loop())

    async def aclose(self) -> None:
        if self._prober is not None:
            self._prober.cancel()
            try:
                await self._prober
            except asyncio.CancelledError:
                pass
            self._prober = None
        self.save_metrics()

    # ── persistence and status ────────────────────────────────────────────────
    def _touch(self, force: bool = False) -> None:
        self._dirty += 1
        if force or self._dirty >= 5:
            self.save_metrics()

    def save_metrics(self) -> None:
        if self.metrics_path is None:
            return
        self._dirty = 0
        try:
            self.metrics_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.metrics_path.with_suffix(".tmp")
            payload = {"version": 1, "saved_at": time.time(), "models": {k: v.to_dict() for k, v in self.stats.items()}}
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            os.replace(tmp, self.metrics_path)
        except OSError as exc:
            log.warning("couldn't save router metrics: %s", exc)

    def load_metrics(self) -> None:
        if self.metrics_path is None or not self.metrics_path.exists():
            return
        try:
            data = json.loads(self.metrics_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log.warning("ignoring unreadable router metrics at %s", self.metrics_path)
            return
        for model, d in data.get("models", {}).items():
            if model in self.stats:
                self.stats[model] = ModelStats.from_dict(d)

    def status(self) -> dict[str, Any]:
        """Health for /health/engine. Model ids, states and numbers only: never keys or prompts."""
        ranked = {c.spec.id: i + 1 for i, c in enumerate(self.plan(RouteHint()))}
        ranked_deep = {c.spec.id: i + 1 for i, c in enumerate(self.plan(RouteHint(extra={"pool": "advanced"})))}
        models = []
        for spec in self.specs.values():
            stats = self.stats[spec.id]
            q, source = self.quality(spec, "en")
            probes = list(stats.probes)
            models.append(
                {
                    "id": spec.id,
                    "tier": spec.tier,
                    "interactive": spec.interactive,
                    "advanced": spec.advanced,
                    "languages": list(spec.languages) or None,
                    "excluded_reason": spec.excluded_reason or None,
                    "configured": self._usable(spec),
                    "breaker": self.breakers[spec.id].snapshot(),
                    "rank_default": ranked.get(spec.id),
                    "rank_deep": ranked_deep.get(spec.id),
                    "quality_en": round(q, 3),
                    "quality_source": source,
                    "latency_p50_ms": stats.p(0.5),
                    "latency_p95_ms": stats.p(0.95),
                    "expected_ms": self.expected_ms(spec),
                    "success_rate": round(sum(stats.outcomes) / len(stats.outcomes), 3) if stats.outcomes else None,
                    "requests": len(stats.outcomes),
                    "last_error": stats.last_error or None,
                    "probes_ok": sum(1 for ok, _ in probes if ok),
                    "probes": len(probes),
                    "probe_p50_ms": int(statistics.median(ms for ok, ms in probes if ok))
                    if any(ok for ok, _ in probes)
                    else None,
                }
            )
        return {
            "routing": "auto",
            "quality_floor": self.quality_floor,
            "quality_band": self.quality_band,
            "deadline_ms": self.deadline_ms,
            "measured": bool(self.scores),
            "models": models,
        }


def build_router(settings: Any, provider_factory: Any = None) -> ModelRouter:
    """The NVIDIA model router from settings. `provider_factory(settings, spec)` is for tests."""
    from app.engine.openai_compat import nvidia_provider

    registry_path = Path(settings.router_registry_path) if settings.router_registry_path else DEFAULT_REGISTRY
    scores_path = Path(settings.router_scores_path) if settings.router_scores_path else DEFAULT_SCORES
    specs = [s for s in load_registry(registry_path) if s.provider == "nvidia"]
    if settings.router_models:
        allowed = set(settings.router_models)
        specs = [s for s in specs if s.id in allowed]

    def default_factory(settings: Any, spec: ModelSpec) -> LLMProvider:
        return nvidia_provider(
            settings,
            model=spec.id,
            reasoning_effort=spec.reasoning_effort,
            max_tokens=spec.max_tokens,
            timeout_seconds=spec.timeout_s,
            max_retries=0,  # the router fails over instead of retrying a slow model
            extra_body=spec.extra_body,
        )

    factory = provider_factory or default_factory
    return ModelRouter(
        specs,
        {s.id: factory(settings, s) for s in specs},
        scores=load_scores(scores_path),
        quality_floor=settings.router_quality_floor,
        quality_band=settings.router_quality_band,
        min_language_ok=settings.router_min_language_ok,
        deadline_ms=settings.engine_deadline_ms,
        breaker_threshold=settings.router_breaker_threshold,
        breaker_cooldown_s=settings.router_breaker_cooldown_seconds,
        breaker_max_cooldown_s=settings.router_breaker_max_cooldown_seconds,
        metrics_path=Path(settings.router_metrics_path) if settings.router_metrics_path else None,
    )
