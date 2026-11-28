"""UNI Engine pipeline (spec §23).

User Input → Intent Analyzer → Context Engine → Skill Router → Prompt Architect →
Deterministic Validation → (Repair) → [Deep: Independent Evaluation → Refinement] → Final Prompt

Quick (real time): one compile call on an interactive model, then deterministic validation in Python.
  Only when validation finds a hard problem (a dropped name, number, currency, unit or constraint,
  invented numbers, the wrong language) does one bounded repair call run. 1 call, 2 on failure.
Deep (the user accepts a longer wait): a stronger model compiles, the same validation and repair run,
  then a different model scores the prompt and bounded refinement may follow.
Auto: Deep for high-complexity prompts, Quick otherwise.

A result that still fails validation is returned with status "failed" and the problems listed, never
as a success. If the provider is missing or fails, the local compilation is returned with a warning.
The model's own score is never treated as proof of quality: validation decides pass or fail.
"""

import logging
import time
import uuid
from dataclasses import dataclass

from pydantic import ValidationError

from app.engine import architect
from app.engine.evaluator import heuristic_evaluation, model_evaluation
from app.engine.formats import target_note, target_warnings
from app.engine.intent import Analysis, analyze
from app.engine.local import build_intent, compile_local, missing_context, paste_question
from app.engine.providers import Deadline, LLMProvider, ProviderError, ProviderResult, RouteHint
from app.engine.router import RoutedSkill, route
from app.engine.schemas import (
    ActivatedSkill,
    ContextReport,
    Evaluation,
    Improvement,
    Intent,
    OptimizeRequest,
    OptimizeResponse,
    Usage,
    ValidationIssue,
    ValidationReport,
)
from app.engine.skills import SkillRegistry
from app.engine.validation import Validation, split_questions, validate

log = logging.getLogger("uni.engine")

# Prompt depth per resolved mode: the architect guidance and the skills that are always on. The format comes
# from formats.format_policy, not from the mode.
STYLE = {"quick": "quick", "deep": "advanced"}
POOL = {"quick": "interactive", "deep": "advanced"}
DEEP_REFINE_THRESHOLD = 8.0
# An optional step (Deep quality check, refinement) only starts with this much of the target left.
MIN_STEP_SECONDS = 1.5
# A repair call only starts with this much of the hard deadline left (a repair rewrites the prompt).
MIN_REPAIR_SECONDS = 2.5
CHECKS = [
    "names and places",
    "numbers",
    "currencies",
    "units",
    "explicit constraints",
    "language",
    "intent",
    "deliverable",
    "unsupported claims",
    "changed settings",
    "prompt quality",
]
# Soft validation issues that Deep mode fixes in a refinement round; Quick only reports them.
DEEP_POLISH = {"meta_leakage"}
POLISH_SLACK = 0.5  # a cleaned-up version may score this much lower and still replace the current one

TIME_LIMIT_WARNING = "Scored with rule-based checks to stay within the time limit."
FAILED_WARNING = "This optimized prompt failed validation. Review the problems below before you use it."
NO_TIME_TO_REPAIR = "There wasn't time to repair it automatically."
REPAIR_FAILED = {
    "timeout": "The automatic repair didn't finish in time.",
    "other": "The automatic repair didn't complete.",
}
SELF_SCORED_WARNING = (
    "No second model was available, so the quality score comes from the model that wrote the prompt. Treat it as a hint."
)
_PROVIDER_WARNINGS = {
    "auth": "AI engine not configured. Used the local engine instead (no AI call).",
    "rate_limited": "The AI provider is busy. Used the local engine instead (no AI call).",
    "unavailable": "The AI provider is unavailable. Used the local engine instead (no AI call).",
    "timeout": "The AI model didn't answer in time. Used the local engine instead (no AI call).",
    "refused": "The AI model declined this prompt. Used the local engine instead.",
    "invalid_output": "The AI returned an unusable result. Used the local engine instead.",
    "bad_request": "The AI provider rejected the request. Used the local engine instead.",
}


def resolve_mode(mode: str, analysis: Analysis) -> str:
    if mode in ("deep", "advanced"):
        return "deep"
    if mode == "quick":
        return "quick"
    return "deep" if analysis.complexity == "high" else "quick"  # auto (and legacy "professional")


def _count(usage: Usage, out: ProviderResult) -> None:
    usage.input_tokens += out.input_tokens
    usage.output_tokens += out.output_tokens
    usage.calls += 1
    usage.provider_ms += out.latency_ms


@dataclass
class EngineResult:
    response: OptimizeResponse
    skill_ids: list[str]


def _activated(skills: list[RoutedSkill]) -> list[ActivatedSkill]:
    return [
        ActivatedSkill(
            id=r.skill.id, name=r.skill.meta.name, category=r.skill.meta.category, score=round(r.score, 2), reason=r.reason
        )
        for r in skills
    ]


def _local(req: OptimizeRequest, analysis: Analysis, skills: list[RoutedSkill], style: str, warnings: list[str]):
    optimized, context, improvements, questions = compile_local(
        req.prompt, analysis, skills, style, req.platform, req.custom_instructions
    )
    intent = build_intent(req.prompt, analysis, context.missing, req.target_model)
    evaluation = heuristic_evaluation(req.prompt, optimized, analysis, sum(r.skill.meta.category != "core" for r in skills))
    if analysis.language not in ("en", "fr"):
        warnings.append("The local engine adds its guidance in English. The AI engine writes fully in your language.")
    return optimized, intent, context, improvements, questions, evaluation


def _strip_questions(original: str, optimized: str, questions: list[str]) -> tuple[str, list[str]]:
    """Questions for the user go in the clarifying-questions list, never inside the prompt they send."""
    text, moved = split_questions(optimized, original)
    if not moved:
        return optimized, questions
    return text, list(dict.fromkeys(questions + moved))[:3]


def _feedback(provider: LLMProvider, model: str | None, score: float) -> None:
    """Tell a routing provider how good the answer was, by rule-based checks (never the model's own grade)."""
    report = getattr(provider, "report_quality", None)
    if report is None or not model:
        return
    report(model, max(0.0, min(1.0, score)))


def _hint(base: RouteHint, purpose: str, deadline: Deadline | None, **extra: object) -> RouteHint:
    """Route hint for one call. budget_ms lets the router skip models that can't answer in the time left."""
    merged = {**base.extra, **extra}
    if deadline is not None:
        merged["budget_ms"] = int(deadline.remaining() * 1000)
    return RouteHint(purpose=purpose, language=base.language, complexity=base.complexity, extra=merged)


def _polish(v: Validation) -> list[str]:
    """Soft issues worth one Deep refinement round even when the score is already high."""
    return [i.instruction for i in v.issues if i.code in DEEP_POLISH and i.instruction]


def _report(v: Validation, first: list[str], repaired: bool) -> ValidationReport:
    status = "failed" if v.hard else ("repaired" if first else "passed")
    remaining = [f"{i.code}:{i.detail}" for i in v.hard]
    return ValidationReport(
        status=status,  # type: ignore[arg-type]
        issues=[ValidationIssue(code=i.code, severity=i.severity, message=i.message) for i in v.issues],  # type: ignore[arg-type]
        repair_attempted=repaired,
        fixed=[k.split(":", 1)[0] for k in first if k not in remaining],
        checked=CHECKS,
    )


async def run(
    req: OptimizeRequest,
    registry: SkillRegistry,
    provider: LLMProvider,
    max_refinements: int,
    *,
    deadline: Deadline | None = None,
    target: Deadline | None = None,
    deep_deadline: Deadline | None = None,
    deep_target: Deadline | None = None,
) -> EngineResult:
    """`deadline`/`target`: hard and soft limits for Quick. `deep_deadline`/`deep_target`: the same for Deep
    (fall back to the Quick ones). The local fallback still answers after a deadline passes."""
    started = time.perf_counter()
    analysis = analyze(req.prompt, req.language)
    resolved = resolve_mode(req.mode, analysis)
    style = STYLE[resolved]
    if resolved == "deep":
        deadline, target = deep_deadline or deadline, deep_target or target
    soft = target or deadline
    if soft is not None and deadline is not None and deadline.at < soft.at:
        soft = deadline

    def room() -> bool:
        return soft is None or soft.remaining() >= MIN_STEP_SECONDS

    def repair_room() -> bool:
        return deadline is None or deadline.remaining() >= MIN_REPAIR_SECONDS

    base = RouteHint(
        purpose="compile",
        language=analysis.language,
        complexity=analysis.complexity,
        extra={"mode": resolved, "pool": POOL[resolved]},
    )
    routed = route(registry, req.prompt, analysis, style, req.pinned_skills, req.disabled_skills)
    warnings: list[str] = []
    usage = Usage(input_tokens=0, output_tokens=0)
    model_name: str | None = None
    evaluator_model: str | None = None
    provider_name: str | None = None
    rounds = 0
    engine_mode = "local"
    report: ValidationReport | None = None

    result: tuple[str, Intent, ContextReport, list[Improvement], list[str], Evaluation] | None = None
    final_skills = routed

    if provider.configured:
        try:
            system, user = architect.compile_messages(
                req.prompt, analysis, routed, style, req.platform, req.target_model, req.custom_instructions
            )
            out = await provider.generate_json(
                system=system,
                user=user,
                schema=architect.COMPILE_SCHEMA,
                deadline=deadline,
                hint=_hint(base, "compile", deadline),
            )
            _count(usage, out)
            model_name = out.model
            provider_name = out.provider or provider.name
            data = out.data

            optimized = str(data["optimized_prompt"]).strip()
            if not optimized:
                raise ProviderError("invalid_output", "empty optimized prompt")
            intent = Intent.model_validate({**data["intent"], "target_model": req.target_model})
            context = ContextReport.model_validate(data["context"])
            improvements = [Improvement.model_validate(i) for i in data["improvements"]][:8]
            # Blank entries dropped: a live run returned [""] for a missing query (2026-11-27).
            questions = [str(q).strip() for q in data["clarifying_questions"] if str(q).strip()][:3]
            optimized, questions = _strip_questions(req.prompt, optimized, questions)
            if analysis.execution_policy == "ask_first" and not questions:  # the missing input is always asked for
                questions = [paste_question(item) for item in analysis.blocking_inputs][:3]

            # The model may only narrow the routed set, never add skills we didn't route.
            allowed = {r.skill.id for r in routed}
            picked = [sid for sid in data["selected_skill_ids"] if sid in allowed]
            core_ids = {r.skill.id for r in routed if r.skill.meta.category == "core"}
            final_skills = [r for r in routed if r.skill.id in core_ids or r.skill.id in picked] or routed
            engine_mode = "ai"

            # Deterministic validation, then one bounded repair call only if it failed.
            checked = validate(req.prompt, optimized, analysis)
            first_hard = len(checked.hard)
            first_issues = [f"{i.code}:{i.detail}" for i in checked.hard]
            repaired = False  # a repair call answered
            repair_error = ""
            if checked.hard and repair_room():
                repaired = True
                try:
                    rsys, ruser = architect.refine_messages(system, req.prompt, optimized, [i.instruction for i in checked.hard])
                    rout = await provider.generate_json(
                        system=rsys,
                        user=ruser,
                        schema=architect.REFINE_SCHEMA,
                        deadline=deadline,
                        hint=_hint(base, "refine", None),  # short call: bounded by the hard deadline only
                    )
                    _count(usage, rout)
                    candidate = str(rout.data["optimized_prompt"]).strip()
                    candidate, questions = _strip_questions(req.prompt, candidate, questions)
                    if candidate:
                        again = validate(req.prompt, candidate, analysis)
                        if len(again.hard) < len(checked.hard):  # keep the repair only if it fixed something
                            optimized, checked = candidate, again
                            improvements = [Improvement.model_validate(i) for i in rout.data["improvements"]][:8] or improvements
                except ProviderError as exc:
                    log.warning("repair call failed: %s", exc.kind)
                    repaired, repair_error = False, exc.kind
                except (KeyError, TypeError, ValueError, ValidationError) as exc:
                    log.warning("repair call returned an unusable result: %s", exc)
            if checked.hard:
                if repaired:
                    warnings.append(FAILED_WARNING)
                elif repair_error:
                    warnings.append(f"{FAILED_WARNING} {REPAIR_FAILED.get(repair_error, REPAIR_FAILED['other'])}")
                else:
                    warnings.append(f"{FAILED_WARNING} {NO_TIME_TO_REPAIR}")
            report = _report(checked, first_issues, repaired)

            evaluation = heuristic_evaluation(req.prompt, optimized, analysis, len(picked))
            if resolved == "deep" and not room():
                warnings.append(TIME_LIMIT_WARNING)
            elif resolved == "deep":
                try:
                    evaluation, issues, evaluator_model = await _evaluate(
                        provider, req, optimized, usage, soft, _hint(base, "evaluate", soft, exclude=[model_name])
                    )
                    polish = _polish(checked)
                    while ((evaluation.overall < DEEP_REFINE_THRESHOLD and issues) or polish) and rounds < max_refinements:
                        if not room():
                            warnings.append("Stopped refining to stay within the time limit.")
                            break
                        rsys, ruser = architect.refine_messages(system, req.prompt, optimized, polish + issues)
                        rout = await provider.generate_json(
                            system=rsys,
                            user=ruser,
                            schema=architect.REFINE_SCHEMA,
                            deadline=soft,
                            hint=_hint(base, "refine", soft),
                        )
                        _count(usage, rout)
                        candidate = str(rout.data["optimized_prompt"]).strip()
                        candidate, questions = _strip_questions(req.prompt, candidate, questions)
                        if not candidate:
                            break
                        rounds += 1
                        cand_check = validate(req.prompt, candidate, analysis)
                        if len(cand_check.hard) > len(checked.hard) or not room():
                            break  # never trade a validated fact for a higher model score
                        new_eval, new_issues, new_by = await _evaluate(
                            provider, req, candidate, usage, soft, _hint(base, "evaluate", soft, exclude=[model_name])
                        )
                        cand_polish = _polish(cand_check)
                        cleaned = len(cand_polish) < len(polish) and new_eval.overall >= evaluation.overall - POLISH_SLACK
                        if new_eval.overall >= evaluation.overall or cleaned:  # keep the best version, never regress
                            optimized, evaluation, issues, evaluator_model = candidate, new_eval, new_issues, new_by
                            checked, polish = cand_check, cand_polish
                            improvements = [Improvement.model_validate(i) for i in rout.data["improvements"]][:8] or improvements
                            report = _report(checked, first_issues, repaired)
                        else:
                            break
                    if evaluator_model and evaluator_model == model_name:
                        warnings.append(SELF_SCORED_WARNING)
                except ProviderError as exc:
                    # Keep the AI-compiled prompt; only the scoring step degraded.
                    log.warning("evaluation/refinement degraded: %s", exc.kind)
                    warnings.append(
                        TIME_LIMIT_WARNING
                        if exc.kind == "timeout"
                        else "The AI quality check didn't complete. Showing rule-based checks instead."
                    )
                except (KeyError, TypeError, ValueError, ValidationError) as exc:
                    log.warning("evaluation/refinement degraded: %s", exc)
                    warnings.append("The AI quality check didn't complete. Showing rule-based checks instead.")

            warnings.extend(i.message for i in checked.issues)
            result = (optimized, intent, context, improvements, questions, evaluation)
            _feedback(
                provider,
                model_name,
                heuristic_evaluation(req.prompt, optimized, analysis, 0).overall / 10 - 0.15 * first_hard,
            )
        except ProviderError as exc:
            log.warning("provider fallback: %s (%s)", exc.kind, exc.message)
            warnings.append(_PROVIDER_WARNINGS.get(exc.kind, _PROVIDER_WARNINGS["unavailable"]))
            result, engine_mode = None, "local"
        except (KeyError, TypeError, ValueError, ValidationError) as exc:
            log.warning("invalid provider output: %s", exc)
            warnings.append(_PROVIDER_WARNINGS["invalid_output"])
            result, engine_mode = None, "local"
    else:
        warnings.append(_PROVIDER_WARNINGS["auth"])

    if result is None:
        result = _local(req, analysis, routed, style, warnings)
        final_skills = routed
        model_name = evaluator_model = provider_name = None
        rounds = 0
        usage = Usage(input_tokens=0, output_tokens=0)
        # The local engine keeps the user's prompt verbatim; validation is for AI-written prompts.
        report = ValidationReport(status="skipped", checked=[])

    optimized, intent, context, improvements, questions, evaluation = result
    # What the target can't do, or a documented limit the request goes past: for the user, never in the prompt.
    note = target_note(analysis, req.prompt, req.platform)
    warnings[:0] = target_warnings(analysis, req.prompt, req.platform) + ([note] if note else [])
    if len(optimized) > max(4000, len(req.prompt) * 12):
        warnings.append("The optimized prompt is much longer than your original. Consider trimming it.")
    if not context.missing and engine_mode == "local":
        context.missing = missing_context(req.prompt, final_skills)

    response = OptimizeResponse(
        id=str(uuid.uuid4()),
        engine_mode=engine_mode,  # type: ignore[arg-type]
        mode=req.mode,
        resolved_mode=resolved,  # type: ignore[arg-type]
        original=req.prompt,
        optimized=optimized,
        intent=intent,
        context=context,
        skills=_activated(final_skills),
        evaluation=evaluation,
        improvements=improvements,
        clarifying_questions=questions,
        refinement_rounds=rounds,
        warnings=list(dict.fromkeys(warnings)),
        provider=provider_name,
        model=model_name,
        evaluator_model=evaluator_model,
        validation=report,
        usage=usage if engine_mode == "ai" else None,
        latency_ms=int((time.perf_counter() - started) * 1000),
        saved=False,
    )
    return EngineResult(response=response, skill_ids=[s.id for s in response.skills])


async def _evaluate(
    provider: LLMProvider,
    req: OptimizeRequest,
    optimized: str,
    usage: Usage,
    deadline: Deadline | None,
    hint: RouteHint,
) -> tuple[Evaluation, list[str], str | None]:
    system, user = architect.evaluate_messages(req.prompt, optimized, req.platform)
    out = await provider.generate_json(
        system=system, user=user, schema=architect.EVALUATE_SCHEMA, max_tokens=4000, deadline=deadline, hint=hint
    )
    _count(usage, out)
    evaluation = model_evaluation(out.data["criteria"])
    return evaluation, [str(i) for i in out.data.get("top_issues", [])][:3], out.model
