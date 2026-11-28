"""Database schema (spec §41). Portable across PostgreSQL (prod) and SQLite (local dev/tests).

Tenant isolation: every user-owned row carries `user_id` with ON DELETE CASCADE, and every
query in the routers filters by the authenticated user's id. Account deletion therefore
removes all of a user's data in one statement.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Timezone-aware datetimes everywhere; SQLite returns naive values, so re-attach UTC."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("naive datetime")
        return value

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, primary_key=True, default=uuid.uuid4)


def _owner() -> Mapped[uuid.UUID]:
    return mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), index=True)


def _created() -> Mapped[datetime]:
    return mapped_column(UTCDateTime, default=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    email_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    plan: Mapped[str] = mapped_column(String(32), default="free")
    created_at: Mapped[datetime] = _created()
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    profile: Mapped["Profile"] = relationship(back_populates="user", cascade="all, delete-orphan", uselist=False)


class Profile(Base):
    """Per-user preferences, including privacy controls (spec §43). Defaults are privacy-first."""

    __tablename__ = "profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    default_mode: Mapped[str] = mapped_column(String(16), default="auto")
    custom_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    sync_prompt_history: Mapped[bool] = mapped_column(Boolean, default=False)
    track_activity: Mapped[bool] = mapped_column(Boolean, default=True)
    history_retention_days: Mapped[int] = mapped_column(Integer, default=90)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="profile")


class Device(Base):
    """A signed-in session (web browser or extension install). Holds the hashed refresh token."""

    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    kind: Mapped[str] = mapped_column(String(16))  # web | extension
    name: Mapped[str] = mapped_column(String(120))
    refresh_token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    refresh_expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    # The token this one replaced. Presenting it again means it was copied: the device is revoked.
    previous_refresh_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    rotated_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = _created()
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class AuthToken(Base):
    """Single-use, hashed, expiring tokens: email verification, password reset, extension pairing."""

    __tablename__ = "auth_tokens"
    __table_args__ = (Index("ix_auth_tokens_lookup", "purpose", "token_hash"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    purpose: Mapped[str] = mapped_column(String(24))  # verify_email | reset_password | pair_device
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    used_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = _created()


class ProviderCapability(Base):
    """Server-side mirror of packages/integrations — what each integration verifiably supports."""

    __tablename__ = "provider_capabilities"
    __table_args__ = (UniqueConstraint("provider_id", "capability"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_id: Mapped[str] = mapped_column(String(64), index=True)
    capability: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # supported | planned | unavailable
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (UniqueConstraint("user_id", "provider_id", "label"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    provider_id: Mapped[str] = mapped_column(String(64))
    method: Mapped[str] = mapped_column(String(16))  # extension | api_key | oauth | mcp | manual
    label: Mapped[str] = mapped_column(String(120), default="default")
    status: Mapped[str] = mapped_column(String(16), default="disconnected")
    # Encrypted at rest when present (Phase 5). Never returned by the API.
    credential_ciphertext: Mapped[bytes | None] = mapped_column(nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = _created()


class Subscription(Base):
    """AI subscriptions the user tracks. `kind` keeps consumer plans apart from API billing (spec §34):
    a ChatGPT Plus plan never implies OpenAI API credits."""

    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    provider_id: Mapped[str] = mapped_column(String(64))
    provider_name: Mapped[str | None] = mapped_column(String(120), nullable=True)  # only for provider_id "other"
    kind: Mapped[str] = mapped_column(String(16), default="consumer")  # consumer | api
    plan: Mapped[str] = mapped_column(String(120))
    price_minor: Mapped[int] = mapped_column(Integer)  # minor units (cents)
    currency: Mapped[str] = mapped_column(String(3))
    billing_cycle: Mapped[str] = mapped_column(String(16))  # monthly | annual
    renewal_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active")  # active | trial | paused | canceled
    remind_days_before: Mapped[int] = mapped_column(Integer, default=7)  # 0 = no reminder
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="manual")  # manual | synced
    last_synced_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = _created()


class UsageEvent(Base):
    __tablename__ = "usage_events"
    __table_args__ = (Index("ix_usage_user_time", "user_id", "occurred_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    provider_id: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(32))  # interaction | api_request | tokens | cost
    quantity: Mapped[int] = mapped_column(Integer)
    unit: Mapped[str] = mapped_column(String(16))
    source: Mapped[str] = mapped_column(String(16))  # observed | api | manual | estimated
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class OptimizationEvent(Base):
    """Metadata about each optimization. Contains no prompt text — that lives in PromptHistory, opt-in."""

    __tablename__ = "optimization_events"
    __table_args__ = (Index("ix_opt_user_time", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    platform: Mapped[str] = mapped_column(String(32))
    mode: Mapped[str] = mapped_column(String(16))
    engine_mode: Mapped[str] = mapped_column(String(8))
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    skill_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    input_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    output_tokens: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer)
    overall_score: Mapped[float | None] = mapped_column(nullable=True)
    refinement_rounds: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = _created()


class PromptHistory(Base):
    __tablename__ = "prompt_history"
    __table_args__ = (Index("ix_history_user_time", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("optimization_events.id", ondelete="SET NULL"), nullable=True
    )
    platform: Mapped[str] = mapped_column(String(32))
    original: Mapped[str] = mapped_column(Text)
    optimized: Mapped[str] = mapped_column(Text)
    skill_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = _created()
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True, index=True)


class Skill(Base):
    """Catalog mirror of the SKILL.md registry (files are the source of truth)."""

    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(32))
    version: Mapped[str] = mapped_column(String(32))
    description: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)


class SkillPreference(Base):
    __tablename__ = "skill_preferences"
    __table_args__ = (UniqueConstraint("user_id", "skill_id"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    skill_id: Mapped[str] = mapped_column(String(80))
    state: Mapped[str] = mapped_column(String(16))  # pinned | disabled


class McpServer(Base):
    __tablename__ = "mcp_servers"
    __table_args__ = (UniqueConstraint("user_id", "url"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    name: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(2048))
    transport: Mapped[str] = mapped_column(String(24), default="streamable_http")
    auth_type: Mapped[str] = mapped_column(String(16), default="none")  # none | bearer | oauth
    credential_ciphertext: Mapped[bytes | None] = mapped_column(nullable=True)
    # untested | ok | auth_required | unreachable | timeout | blocked | protocol | error
    status: Mapped[str] = mapped_column(String(16), default="untested")
    last_checked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(300), nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # What the server said about itself and offers besides tools (untrusted, size-capped).
    server_info: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    resources: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    prompts: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = _created()


class Permission(Base):
    """One discovered MCP tool and whether the user allows it. New tools start disabled, and a tool whose
    definition changes after discovery is disabled again until the user reviews it."""

    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("mcp_server_id", "tool_name"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    mcp_server_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("mcp_servers.id", ondelete="CASCADE"))
    tool_name: Mapped[str] = mapped_column(String(160))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    description: Mapped[str] = mapped_column(Text, default="")
    input_schema: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    annotations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    definition_hash: Mapped[str] = mapped_column(String(64), default="")
    changed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)  # set when re-disabled
    available: Mapped[bool] = mapped_column(Boolean, default=True)  # false once the server stops listing it


class McpLog(Base):
    """What UNI.AI did with an MCP server: tests and tool calls. Arguments and results are not stored."""

    __tablename__ = "mcp_logs"
    __table_args__ = (Index("ix_mcp_logs_server_time", "mcp_server_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    user_id: Mapped[uuid.UUID] = _owner()
    mcp_server_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("mcp_servers.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(16))  # test | call
    tool_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # ok | tool_error | denied | <failure kind>
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    detail: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = _created()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_user_time", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = _uuid_pk()
    # Kept after account deletion would leak identity, so it cascades too.
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    action: Mapped[str] = mapped_column(String(64))
    detail: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = _created()
