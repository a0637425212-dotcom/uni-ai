"""Profile & privacy controls, prompt history, usage summary, data export and account deletion."""

from collections import Counter
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, select

from app.deps import Auth, DbDep, parse_uuid
from app.errors import ApiError
from app.models import (
    AuditLog,
    Device,
    McpServer,
    OptimizationEvent,
    Permission,
    Profile,
    PromptHistory,
    SkillPreference,
    Subscription,
    User,
    utcnow,
)
from app.security import verify_password

router = APIRouter(prefix="/v1/me", tags=["account"])


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    display_name: str | None
    default_mode: str
    custom_instructions: str | None
    sync_prompt_history: bool
    track_activity: bool
    history_retention_days: int

    @field_validator("default_mode")
    @classmethod
    def _current_mode(cls, v: str) -> str:
        """Profiles saved before Quick/Deep/Auto hold "professional" or "advanced"."""
        return {"professional": "auto", "advanced": "deep"}.get(v, v if v in ("quick", "deep", "auto") else "auto")


class ProfilePatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    display_name: str | None = Field(default=None, max_length=120)
    # "professional" and "advanced" come from older clients and are stored as auto and deep.
    default_mode: Literal["quick", "deep", "auto", "professional", "advanced"] | None = None
    custom_instructions: str | None = Field(default=None, max_length=4000)
    sync_prompt_history: bool | None = None
    track_activity: bool | None = None
    history_retention_days: int | None = Field(default=None, ge=0, le=3650)

    @field_validator("default_mode")
    @classmethod
    def _current_mode(cls, v: str | None) -> str | None:
        return {"professional": "auto", "advanced": "deep"}.get(v, v) if v else v


class HistoryItem(BaseModel):
    id: str
    platform: str
    original: str
    optimized: str
    skill_ids: list[str]
    favorite: bool
    created_at: str


class HistoryPage(BaseModel):
    items: list[HistoryItem]
    total: int


class FavoritePatch(BaseModel):
    favorite: bool


class SkillPrefIn(BaseModel):
    skill_id: str = Field(max_length=80)
    state: Literal["pinned", "disabled", "default"]


class DeleteAccount(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class DayCount(BaseModel):
    date: str
    count: int


class UsageSummary(BaseModel):
    period_days: int
    source: Literal["observed"] = "observed"
    note: str
    optimizations: int
    ai_optimizations: int
    local_optimizations: int
    by_platform: dict[str, int]
    by_day: list[DayCount]
    top_skills: list[tuple[str, int]]
    engine_tokens: dict[str, int]
    average_quality: float | None
    subscriptions_tracked: int
    tracking_enabled: bool


async def _profile(db, user_id) -> Profile:
    p = await db.get(Profile, user_id)
    if p is None:
        p = Profile(user_id=user_id)
        db.add(p)
        await db.flush()
    return p


@router.get("/profile", response_model=ProfileOut)
async def get_profile(auth: Auth, db: DbDep) -> Profile:
    p = await _profile(db, auth.user.id)
    await db.commit()
    return p


@router.patch("/profile", response_model=ProfileOut)
async def patch_profile(body: ProfilePatch, auth: Auth, db: DbDep) -> Profile:
    p = await _profile(db, auth.user.id)
    changes = body.model_dump(exclude_unset=True)
    for k, v in changes.items():
        setattr(p, k, v)
    if changes.get("sync_prompt_history") is False:
        # Turning sync off is a privacy action: stop keeping what was synced.
        await db.execute(delete(PromptHistory).where(PromptHistory.user_id == auth.user.id))
    db.add(AuditLog(user_id=auth.user.id, action="profile.updated", detail={"fields": sorted(changes)}))
    await db.commit()
    return p


@router.put("/skill-preferences", status_code=status.HTTP_204_NO_CONTENT)
async def set_skill_preference(body: SkillPrefIn, auth: Auth, db: DbDep) -> Response:
    existing = (
        await db.execute(
            select(SkillPreference).where(SkillPreference.user_id == auth.user.id, SkillPreference.skill_id == body.skill_id)
        )
    ).scalar_one_or_none()
    if body.state == "default":
        if existing:
            await db.delete(existing)
    elif existing:
        existing.state = body.state
    else:
        db.add(SkillPreference(user_id=auth.user.id, skill_id=body.skill_id, state=body.state))
    await db.commit()
    return Response(status_code=204)


@router.get("/skill-preferences", response_model=dict[str, str])
async def get_skill_preferences(auth: Auth, db: DbDep) -> dict[str, str]:
    rows = (await db.execute(select(SkillPreference).where(SkillPreference.user_id == auth.user.id))).scalars()
    return {r.skill_id: r.state for r in rows}


# ---------------------------------------------------------------- history


def _visible(user_id):
    now = utcnow()
    return (PromptHistory.user_id == user_id) & (PromptHistory.expires_at.is_(None) | (PromptHistory.expires_at > now))


@router.get("/history", response_model=HistoryPage)
async def list_history(
    auth: Auth,
    db: DbDep,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    favorites: bool = False,
    q: str | None = Query(default=None, max_length=200),
) -> HistoryPage:
    cond = _visible(auth.user.id)
    if favorites:
        cond = cond & PromptHistory.favorite.is_(True)
    if q:
        like = f"%{q.replace('%', r'\%').replace('_', r'\_')}%"
        cond = cond & (PromptHistory.original.ilike(like, escape="\\") | PromptHistory.optimized.ilike(like, escape="\\"))
    total = (await db.execute(select(func.count()).select_from(PromptHistory).where(cond))).scalar_one()
    rows = (
        await db.execute(select(PromptHistory).where(cond).order_by(PromptHistory.created_at.desc()).limit(limit).offset(offset))
    ).scalars()
    return HistoryPage(
        total=total,
        items=[
            HistoryItem(
                id=str(r.id),
                platform=r.platform,
                original=r.original,
                optimized=r.optimized,
                skill_ids=r.skill_ids,
                favorite=r.favorite,
                created_at=r.created_at.isoformat(),
            )
            for r in rows
        ],
    )


async def _own_history(db, auth, item_id: str) -> PromptHistory:
    row = (
        await db.execute(
            select(PromptHistory).where(
                PromptHistory.id == parse_uuid(item_id, "history item"), PromptHistory.user_id == auth.user.id
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ApiError(404, "not_found", "No such history item.")
    return row


@router.patch("/history/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def favorite_history(item_id: str, body: FavoritePatch, auth: Auth, db: DbDep) -> Response:
    row = await _own_history(db, auth, item_id)
    row.favorite = body.favorite
    await db.commit()
    return Response(status_code=204)


@router.delete("/history/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_history_item(item_id: str, auth: Auth, db: DbDep) -> Response:
    await db.delete(await _own_history(db, auth, item_id))
    await db.commit()
    return Response(status_code=204)


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
async def clear_history(auth: Auth, db: DbDep) -> Response:
    await db.execute(delete(PromptHistory).where(PromptHistory.user_id == auth.user.id))
    db.add(AuditLog(user_id=auth.user.id, action="history.cleared"))
    await db.commit()
    return Response(status_code=204)


# ---------------------------------------------------------------- usage


@router.get("/usage", response_model=UsageSummary)
async def usage_summary(auth: Auth, db: DbDep, days: int = Query(default=30, ge=1, le=365)) -> UsageSummary:
    since = utcnow() - timedelta(days=days)
    events = (
        (
            await db.execute(
                select(OptimizationEvent).where(OptimizationEvent.user_id == auth.user.id, OptimizationEvent.created_at >= since)
            )
        )
        .scalars()
        .all()
    )
    profile = await _profile(db, auth.user.id)
    subs = (
        await db.execute(select(func.count()).select_from(Subscription).where(Subscription.user_id == auth.user.id))
    ).scalar_one()

    per_day = Counter(e.created_at.date().isoformat() for e in events)
    skills = Counter(s for e in events for s in e.skill_ids if not s.startswith("core."))
    scores = [e.overall_score for e in events if e.overall_score is not None]
    today = utcnow().date()
    return UsageSummary(
        period_days=days,
        note="Counts optimizations made through UNI.AI while signed in. This is not your total usage of any AI platform.",
        optimizations=len(events),
        ai_optimizations=sum(e.engine_mode == "ai" for e in events),
        local_optimizations=sum(e.engine_mode == "local" for e in events),
        by_platform=dict(Counter(e.platform for e in events)),
        by_day=[
            DayCount(date=(d := (today - timedelta(days=i)).isoformat()), count=per_day.get(d, 0))
            for i in range(min(days, 90) - 1, -1, -1)
        ],
        top_skills=skills.most_common(8),
        engine_tokens={"input": sum(e.input_tokens or 0 for e in events), "output": sum(e.output_tokens or 0 for e in events)},
        average_quality=round(sum(scores) / len(scores), 1) if scores else None,
        subscriptions_tracked=subs,
        tracking_enabled=profile.track_activity,
    )


# ---------------------------------------------------------------- export & delete


@router.get("/export")
async def export_data(auth: Auth, db: DbDep) -> dict:
    uid = auth.user.id
    history = (await db.execute(select(PromptHistory).where(PromptHistory.user_id == uid))).scalars().all()
    events = (await db.execute(select(OptimizationEvent).where(OptimizationEvent.user_id == uid))).scalars().all()
    devices = (await db.execute(select(Device).where(Device.user_id == uid))).scalars().all()
    subs = (await db.execute(select(Subscription).where(Subscription.user_id == uid))).scalars().all()
    mcp_servers = (await db.execute(select(McpServer).where(McpServer.user_id == uid))).scalars().all()
    tools = (await db.execute(select(Permission).where(Permission.user_id == uid))).scalars().all()
    profile = await _profile(db, uid)
    db.add(AuditLog(user_id=uid, action="account.exported"))
    await db.commit()
    return {
        "exported_at": utcnow().isoformat(),
        "user": {
            "id": str(uid),
            "email": auth.user.email,
            "created_at": auth.user.created_at.isoformat(),
            "email_verified": auth.user.email_verified_at is not None,
        },
        "profile": ProfileOut.model_validate(profile).model_dump(),
        "prompt_history": [
            {
                "platform": h.platform,
                "original": h.original,
                "optimized": h.optimized,
                "favorite": h.favorite,
                "created_at": h.created_at.isoformat(),
            }
            for h in history
        ],
        "optimization_events": [
            {
                "platform": e.platform,
                "mode": e.mode,
                "engine_mode": e.engine_mode,
                "skills": e.skill_ids,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
        "devices": [
            {"kind": d.kind, "name": d.name, "created_at": d.created_at.isoformat(), "revoked": d.revoked_at is not None}
            for d in devices
        ],
        "subscriptions": [
            {
                "provider_id": s.provider_id,
                "provider_name": s.provider_name,
                "kind": s.kind,
                "plan": s.plan,
                "price_minor": s.price_minor,
                "currency": s.currency,
                "billing_cycle": s.billing_cycle,
                "renewal_date": s.renewal_date.isoformat() if s.renewal_date else None,
                "status": s.status,
                "source": s.source,
                "notes": s.notes,
            }
            for s in subs
        ],
        # MCP servers and the tools the user allowed. Tokens are never exported.
        "mcp_servers": [
            {
                "name": m.name,
                "url": m.url,
                "auth_type": m.auth_type,
                "has_token": m.credential_ciphertext is not None,
                "created_at": m.created_at.isoformat(),
                "tools": [
                    {"name": t.tool_name, "enabled": t.enabled, "available": t.available}
                    for t in tools
                    if t.mcp_server_id == m.id
                ],
            }
            for m in mcp_servers
        ],
    }


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(body: DeleteAccount, auth: Auth, db: DbDep) -> Response:
    if not verify_password(body.password, auth.user.password_hash):
        raise ApiError(403, "invalid_credentials", "Password is incorrect.")
    # ON DELETE CASCADE removes every user-owned row (profiles, devices, history, events, audit logs, ...).
    await db.execute(delete(User).where(User.id == auth.user.id))
    await db.commit()
    return Response(status_code=204)
