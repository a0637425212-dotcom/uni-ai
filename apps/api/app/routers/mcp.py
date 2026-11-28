"""MCP Hub (spec §38): connect remote MCP servers, discover what they offer, choose which tools may run,
test connections, run an allowed tool by hand, and see what happened.

Security rules this module keeps:
- Remote Streamable HTTP servers only. Every address is checked against private networks on every connection
  (`app.mcphub.netguard`), with time limits on connecting and on each call.
- Tokens are encrypted at rest (`app.mcphub.secrets`) and never returned or logged.
- Every tool starts disabled. A tool whose name, description, schema or hints change after the user reviewed
  it is disabled again until they look at it.
- A tool runs only when the user asks for it here and it is enabled. Nothing runs automatically, and the UNI
  Engine doesn't use MCP tools yet.
- What a server sends back is untrusted data: size-capped, shown as plain text, never treated as instructions.
- The log records what ran, when, how it ended and how long it took. Not arguments, not results.
- Each user sees only their own servers.
"""

import json
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, select

from app.config import get_settings
from app.deps import Auth, DbDep, parse_uuid
from app.errors import ApiError
from app.mcphub import client as mcp_client
from app.mcphub.netguard import BlockedAddress, validate_url
from app.mcphub.secrets import decrypt, encrypt
from app.models import AuditLog, McpLog, McpServer, Permission, utcnow
from app.ratelimit import limiter

router = APIRouter(prefix="/v1/me/mcp", tags=["mcp"])

MAX_SERVERS = 20
MAX_ARGUMENT_BYTES = 16_000
LOG_LIMIT = 50
UNTRUSTED_NOTE = "Output from the MCP server, shown as it came. Treat it as untrusted content."


# ---------------------------------------------------------------- schemas


class ServerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    url: str = Field(min_length=8, max_length=2048)
    token: str | None = Field(default=None, max_length=4096)

    @field_validator("name", mode="before")
    @classmethod
    def _strip(cls, v: Any) -> Any:
        return " ".join(v.split()) if isinstance(v, str) else v

    @field_validator("token")
    @classmethod
    def _token(cls, v: str | None) -> str | None:
        v = (v or "").strip()
        if v.lower().startswith("bearer "):
            v = v[7:].strip()
        if any(c in v for c in "\r\n"):
            raise ValueError("the token can't contain line breaks")
        return v or None


class ServerPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    token: str | None = Field(default=None, max_length=4096)  # "" removes the token

    @field_validator("token")
    @classmethod
    def _token(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if v.lower().startswith("bearer "):
            v = v[7:].strip()
        if any(c in v for c in "\r\n"):
            raise ValueError("the token can't contain line breaks")
        return v


class ToolOut(BaseModel):
    name: str
    title: str | None
    description: str
    input_schema: dict[str, Any]
    annotations: dict[str, Any]
    enabled: bool
    changed: bool  # disabled again because its definition changed
    available: bool


class LogOut(BaseModel):
    action: str
    tool_name: str | None
    status: str
    duration_ms: int | None
    detail: str | None
    created_at: datetime


class ServerOut(BaseModel):
    id: str
    name: str
    url: str
    transport: str
    auth_type: str
    has_token: bool
    status: str
    last_checked_at: datetime | None
    last_error: str | None
    latency_ms: int | None
    server_info: dict[str, Any]
    tool_count: int
    enabled_tool_count: int
    created_at: datetime


class ServerDetail(ServerOut):
    tools: list[ToolOut]
    resources: list[dict[str, Any]]
    prompts: list[dict[str, Any]]
    logs: list[LogOut]
    note: str


class ToolToggle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=160)
    enabled: bool


class CallIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=160)
    arguments: dict[str, Any] = Field(default_factory=dict)


class CallOut(BaseModel):
    is_error: bool
    text: str
    truncated: bool
    duration_ms: int
    note: str = UNTRUSTED_NOTE


DETAIL_NOTE = (
    "Names, descriptions and hints come from the server and are shown as it sent them. "
    "Hints such as read-only are the server's claims, not something UNI.AI verified."
)


# ---------------------------------------------------------------- helpers


async def _own(db, auth, server_id: str) -> McpServer:
    srv = await db.get(McpServer, parse_uuid(server_id, "server"))
    if srv is None or srv.user_id != auth.user.id:
        raise ApiError(404, "not_found", "No such server.")
    return srv


async def _tools(db, srv: McpServer) -> list[Permission]:
    rows = await db.execute(select(Permission).where(Permission.mcp_server_id == srv.id).order_by(Permission.tool_name))
    return list(rows.scalars().all())


def _out(srv: McpServer, tools: list[Permission]) -> dict[str, Any]:
    return {
        "id": str(srv.id),
        "name": srv.name,
        "url": srv.url,
        "transport": srv.transport,
        "auth_type": srv.auth_type,
        "has_token": srv.credential_ciphertext is not None,
        "status": srv.status,
        "last_checked_at": srv.last_checked_at,
        "last_error": srv.last_error,
        "latency_ms": srv.latency_ms,
        "server_info": srv.server_info or {},
        "tool_count": sum(1 for t in tools if t.available),
        "enabled_tool_count": sum(1 for t in tools if t.enabled and t.available),
        "created_at": srv.created_at,
    }


async def _detail(db, srv: McpServer) -> ServerDetail:
    tools = await _tools(db, srv)
    logs = (
        await db.execute(select(McpLog).where(McpLog.mcp_server_id == srv.id).order_by(McpLog.created_at.desc()).limit(LOG_LIMIT))
    ).scalars()
    return ServerDetail(
        **_out(srv, tools),
        tools=[
            ToolOut(
                name=t.tool_name,
                title=t.title,
                description=t.description,
                input_schema=t.input_schema or {},
                annotations=t.annotations or {},
                enabled=t.enabled,
                changed=t.changed_at is not None,
                available=t.available,
            )
            for t in tools
        ],
        resources=srv.resources or [],
        prompts=srv.prompts or [],
        logs=[
            LogOut(
                action=x.action,
                tool_name=x.tool_name,
                status=x.status,
                duration_ms=x.duration_ms,
                detail=x.detail,
                created_at=x.created_at,
            )
            for x in logs
        ],
        note=DETAIL_NOTE,
    )


def _token(srv: McpServer) -> str | None:
    return decrypt(srv.credential_ciphertext) if srv.credential_ciphertext else None


def _rate(auth) -> None:
    limiter.check(f"mcp:{auth.user.id}", get_settings().rate_limit_mcp_per_minute)


def _check_url(url: str) -> str:
    try:
        return validate_url(url, allow_private=get_settings().mcp_allow_private_networks)
    except BlockedAddress as exc:
        raise ApiError(422, "blocked_address", str(exc)) from exc


async def _sync_tools(db, srv: McpServer, found: list[mcp_client.ToolInfo]) -> None:
    existing = {t.tool_name: t for t in await _tools(db, srv)}
    now = utcnow()
    seen = set()
    for info in found:
        seen.add(info.name)
        perm = existing.get(info.name)
        if perm is None:
            db.add(
                Permission(
                    user_id=srv.user_id,
                    mcp_server_id=srv.id,
                    tool_name=info.name,
                    enabled=False,
                    title=info.title,
                    description=info.description,
                    input_schema=info.input_schema,
                    annotations=info.annotations,
                    definition_hash=info.definition_hash,
                )
            )
            continue
        if perm.definition_hash and perm.definition_hash != info.definition_hash:
            if perm.enabled:
                perm.enabled = False
                perm.changed_at = now
        perm.title, perm.description = info.title, info.description
        perm.input_schema, perm.annotations, perm.definition_hash = info.input_schema, info.annotations, info.definition_hash
        perm.available = True
    for name, perm in existing.items():
        if name not in seen:
            perm.available = False
            perm.enabled = False


# ---------------------------------------------------------------- servers


@router.get("/servers", response_model=list[ServerOut])
async def list_servers(auth: Auth, db: DbDep) -> list[ServerOut]:
    servers = (
        (await db.execute(select(McpServer).where(McpServer.user_id == auth.user.id).order_by(McpServer.created_at)))
        .scalars()
        .all()
    )
    return [ServerOut(**_out(s, await _tools(db, s))) for s in servers]


@router.post("/servers", response_model=ServerDetail, status_code=status.HTTP_201_CREATED)
async def add_server(body: ServerIn, auth: Auth, db: DbDep) -> ServerDetail:
    url = _check_url(body.url)
    count = (await db.execute(select(func.count()).where(McpServer.user_id == auth.user.id))).scalar_one()
    if count >= MAX_SERVERS:
        raise ApiError(409, "limit_reached", f"You can connect up to {MAX_SERVERS} servers.")
    dup = (await db.execute(select(McpServer.id).where(McpServer.user_id == auth.user.id, McpServer.url == url))).first()
    if dup:
        raise ApiError(409, "duplicate", "This server is already connected.")
    srv = McpServer(
        user_id=auth.user.id,
        name=body.name,
        url=url,
        transport="streamable_http",
        auth_type="bearer" if body.token else "none",
        credential_ciphertext=encrypt(body.token) if body.token else None,
        status="untested",
        server_info={},
        resources=[],
        prompts=[],
    )
    db.add(srv)
    db.add(AuditLog(user_id=auth.user.id, action="mcp.server_added", detail={"host": url.split("/")[2]}))
    await db.commit()
    return await _detail(db, srv)


@router.get("/servers/{server_id}", response_model=ServerDetail)
async def get_server(server_id: str, auth: Auth, db: DbDep) -> ServerDetail:
    return await _detail(db, await _own(db, auth, server_id))


@router.patch("/servers/{server_id}", response_model=ServerDetail)
async def update_server(server_id: str, body: ServerPatch, auth: Auth, db: DbDep) -> ServerDetail:
    srv = await _own(db, auth, server_id)
    if body.name is not None:
        srv.name = " ".join(body.name.split())
    if body.token is not None:
        srv.credential_ciphertext = encrypt(body.token) if body.token else None
        srv.auth_type = "bearer" if body.token else "none"
        srv.status = "untested"
        db.add(AuditLog(user_id=auth.user.id, action="mcp.token_changed", detail={"server_id": str(srv.id)}))
    await db.commit()
    return await _detail(db, srv)


@router.delete("/servers/{server_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_server(server_id: str, auth: Auth, db: DbDep) -> Response:
    """Revoke: the stored token, tool permissions and logs go with the server."""
    srv = await _own(db, auth, server_id)
    await db.execute(delete(McpServer).where(McpServer.id == srv.id))
    db.add(AuditLog(user_id=auth.user.id, action="mcp.server_removed", detail={"host": srv.url.split("/")[2]}))
    await db.commit()
    return Response(status_code=204)


@router.post("/servers/{server_id}/test", response_model=ServerDetail)
async def test_server(server_id: str, auth: Auth, db: DbDep) -> ServerDetail:
    """Connect, list tools, resources and prompts, and record the server's health."""
    _rate(auth)
    srv = await _own(db, auth, server_id)
    settings = get_settings()
    srv.last_checked_at = utcnow()
    try:
        catalog, ms = await mcp_client.inspect(
            srv.url,
            _token(srv),
            allow_private=settings.mcp_allow_private_networks,
            limit_seconds=settings.mcp_connect_timeout_seconds,
        )
    except mcp_client.McpFailure as fail:
        srv.status, srv.last_error, srv.latency_ms = fail.kind[:16], fail.message[:300], None
        db.add(
            McpLog(user_id=auth.user.id, mcp_server_id=srv.id, action="test", status=fail.kind[:16], detail=fail.message[:300])
        )
        await db.commit()
        return await _detail(db, srv)
    srv.status, srv.last_error, srv.latency_ms = "ok", None, ms
    srv.server_info = {
        "name": catalog.server_name,
        "version": catalog.server_version,
        "protocol_version": catalog.protocol_version,
        "truncated": catalog.truncated,
    }
    srv.resources, srv.prompts = catalog.resources, catalog.prompts
    await _sync_tools(db, srv, catalog.tools)
    summary = f"{len(catalog.tools)} tools, {len(catalog.resources)} resources, {len(catalog.prompts)} prompts"
    db.add(McpLog(user_id=auth.user.id, mcp_server_id=srv.id, action="test", status="ok", duration_ms=ms, detail=summary))
    await db.commit()
    return await _detail(db, srv)


# ---------------------------------------------------------------- tools


@router.patch("/servers/{server_id}/tools", response_model=ServerDetail)
async def set_tool(server_id: str, body: ToolToggle, auth: Auth, db: DbDep) -> ServerDetail:
    srv = await _own(db, auth, server_id)
    perm = (
        await db.execute(select(Permission).where(Permission.mcp_server_id == srv.id, Permission.tool_name == body.tool))
    ).scalar_one_or_none()
    if perm is None:
        raise ApiError(404, "not_found", "No such tool on this server. Test the connection to refresh the list.")
    if body.enabled and not perm.available:
        raise ApiError(409, "tool_unavailable", "The server no longer offers this tool.")
    perm.enabled = body.enabled
    if body.enabled:
        perm.changed_at = None  # the user has reviewed the current definition
    db.add(
        AuditLog(
            user_id=auth.user.id,
            action="mcp.tool_enabled" if body.enabled else "mcp.tool_disabled",
            detail={"server_id": str(srv.id), "tool": body.tool},
        )
    )
    await db.commit()
    return await _detail(db, srv)


@router.post("/servers/{server_id}/call", response_model=CallOut)
async def call_tool(server_id: str, body: CallIn, auth: Auth, db: DbDep) -> CallOut:
    """Run one enabled tool once, because the user asked for it."""
    _rate(auth)
    srv = await _own(db, auth, server_id)
    if len(json.dumps(body.arguments, default=str)) > MAX_ARGUMENT_BYTES:
        raise ApiError(413, "payload_too_large", f"Arguments are limited to {MAX_ARGUMENT_BYTES // 1000} KB.")
    perm = (
        await db.execute(select(Permission).where(Permission.mcp_server_id == srv.id, Permission.tool_name == body.tool))
    ).scalar_one_or_none()
    if perm is None or not perm.enabled or not perm.available:
        db.add(
            McpLog(
                user_id=auth.user.id,
                mcp_server_id=srv.id,
                action="call",
                tool_name=body.tool[:160],
                status="denied",
                detail="Tool not enabled",
            )
        )
        await db.commit()
        raise ApiError(403, "tool_not_allowed", "Enable this tool before running it.")
    settings = get_settings()
    try:
        outcome, ms = await mcp_client.call(
            srv.url,
            _token(srv),
            body.tool,
            body.arguments,
            allow_private=settings.mcp_allow_private_networks,
            limit_seconds=settings.mcp_call_timeout_seconds,
        )
    except mcp_client.McpFailure as fail:
        db.add(
            McpLog(
                user_id=auth.user.id,
                mcp_server_id=srv.id,
                action="call",
                tool_name=body.tool,
                status=fail.kind[:16],
                detail=fail.message[:300],
            )
        )
        if fail.kind in ("auth_required", "unreachable", "blocked"):
            srv.status, srv.last_error = fail.kind, fail.message[:300]
        await db.commit()
        raise ApiError(502, f"mcp_{fail.kind}", fail.message) from fail
    db.add(
        McpLog(
            user_id=auth.user.id,
            mcp_server_id=srv.id,
            action="call",
            tool_name=body.tool,
            status="tool_error" if outcome.is_error else "ok",
            duration_ms=ms,
            detail=f"{len(outcome.text)} characters returned" + (" (truncated)" if outcome.truncated else ""),
        )
    )
    db.add(AuditLog(user_id=auth.user.id, action="mcp.tool_called", detail={"server_id": str(srv.id), "tool": body.tool}))
    await db.commit()
    return CallOut(is_error=outcome.is_error, text=outcome.text, truncated=outcome.truncated, duration_ms=ms)
