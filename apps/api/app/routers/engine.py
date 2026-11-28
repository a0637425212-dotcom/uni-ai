from datetime import timedelta

from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import select

from app.config import get_settings
from app.deps import DbDep, OptionalAuth
from app.engine import pipeline
from app.engine.providers import Deadline
from app.engine.schemas import OptimizeRequest, OptimizeResponse, SkillSummary
from app.models import OptimizationEvent, Profile, PromptHistory, SkillPreference, utcnow
from app.ratelimit import client_ip, limiter

router = APIRouter(prefix="/v1", tags=["engine"])


class SkillList(BaseModel):
    skills: list[SkillSummary]


@router.get("/skills", response_model=SkillList)
async def list_skills(request: Request) -> SkillList:
    registry = request.app.state.registry
    return SkillList(
        skills=[
            SkillSummary(
                id=s.id, name=s.meta.name, category=s.meta.category, description=s.meta.description, version=s.meta.version
            )
            for s in sorted(registry, key=lambda s: (s.meta.category != "core", s.meta.category, s.meta.name))
        ]
    )


@router.post("/optimize", response_model=OptimizeResponse)
async def optimize(body: OptimizeRequest, request: Request, db: DbDep, auth: OptionalAuth) -> OptimizeResponse:
    settings = get_settings()
    if auth:
        limiter.check(f"opt:u:{auth.user.id}", settings.rate_limit_optimize_per_minute)
    else:
        limiter.check(f"opt:ip:{client_ip(request)}", settings.rate_limit_optimize_anonymous_per_minute)

    profile: Profile | None = None
    if auth:
        profile = await db.get(Profile, auth.user.id)
        prefs = (await db.execute(select(SkillPreference).where(SkillPreference.user_id == auth.user.id))).scalars().all()
        pinned = [p.skill_id for p in prefs if p.state == "pinned"]
        disabled = [p.skill_id for p in prefs if p.state == "disabled"]
        body = body.model_copy(
            update={
                "pinned_skills": list(dict.fromkeys([*body.pinned_skills, *pinned])),
                "disabled_skills": list(dict.fromkeys([*body.disabled_skills, *disabled])),
                "custom_instructions": body.custom_instructions or (profile.custom_instructions if profile else None),
            }
        )

    # The clock starts when the request is accepted: one hard deadline for every AI call.
    # Deep optimization gets its own, longer budget (the user chose to wait); Auto picks one per prompt.
    deadline = Deadline.after(settings.engine_deadline_ms / 1000)
    target = Deadline.after(settings.engine_target_ms / 1000)
    deep_deadline = Deadline.after(settings.engine_deep_deadline_ms / 1000)
    deep_target = Deadline.after(settings.engine_deep_target_ms / 1000)
    result = await pipeline.run(
        body,
        request.app.state.registry,
        request.app.state.provider,
        settings.engine_max_refinements,
        deadline=deadline,
        target=target,
        deep_deadline=deep_deadline,
        deep_target=deep_target,
    )
    response = result.response

    if auth and profile:
        event = None
        if profile.track_activity:
            event = OptimizationEvent(
                user_id=auth.user.id,
                platform=body.platform,
                mode=response.resolved_mode,
                engine_mode=response.engine_mode,
                model=response.model,
                skill_ids=result.skill_ids,
                input_tokens=response.usage.input_tokens if response.usage else None,
                output_tokens=response.usage.output_tokens if response.usage else None,
                latency_ms=response.latency_ms,
                overall_score=response.evaluation.overall,
                refinement_rounds=response.refinement_rounds,
            )
            db.add(event)
            await db.flush()
        if body.save_to_history:
            if profile.sync_prompt_history:
                db.add(
                    PromptHistory(
                        user_id=auth.user.id,
                        event_id=event.id if event else None,
                        platform=body.platform,
                        original=body.prompt,
                        optimized=response.optimized,
                        skill_ids=result.skill_ids,
                        expires_at=utcnow() + timedelta(days=profile.history_retention_days)
                        if profile.history_retention_days > 0
                        else None,
                    )
                )
                response.saved = True
            else:
                response.warnings.append("Not saved: prompt history sync is off in your privacy settings.")
        await db.commit()
    elif body.save_to_history:
        response.warnings.append("Not saved: sign in to keep a prompt history.")

    return response
