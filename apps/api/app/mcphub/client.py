"""Talking to remote MCP servers with the official MCP Python SDK (`mcp`), over Streamable HTTP.

Everything a server sends back (names, descriptions, schemas, tool output) is untrusted data: it is size-capped,
stored and shown as plain text, and never fed to the UNI Engine or treated as an instruction.
"""

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import anyio
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import Implementation

from app.mcphub.netguard import BlockedAddress, GuardedTransport

MAX_ITEMS = 200
MAX_DESCRIPTION = 2000
MAX_SCHEMA_BYTES = 20_000
MAX_RESULT_CHARS = 20_000
CLIENT_NAME = "UNI.AI MCP Hub"


def _transport(allow_private: bool) -> httpx2.AsyncBaseTransport:
    return GuardedTransport(allow_private=allow_private)


# Tests replace this with a transport that reaches an in-process server.
transport_factory: Callable[[bool], httpx2.AsyncBaseTransport] = _transport


@dataclass
class ToolInfo:
    name: str
    title: str | None
    description: str
    input_schema: dict[str, Any]
    annotations: dict[str, Any]
    definition_hash: str


@dataclass
class Catalog:
    server_name: str | None
    server_version: str | None
    protocol_version: str | None
    tools: list[ToolInfo] = field(default_factory=list)
    resources: list[dict[str, Any]] = field(default_factory=list)
    prompts: list[dict[str, Any]] = field(default_factory=list)
    truncated: bool = False


@dataclass
class CallOutcome:
    is_error: bool
    text: str
    truncated: bool


class McpFailure(Exception):
    """A connection or protocol failure, already put into words for the user."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind  # blocked | auth_required | timeout | unreachable | protocol | error
        self.message = message


def _clip(text: str | None, limit: int = MAX_DESCRIPTION) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "…"


def _schema(schema: dict[str, Any] | None) -> dict[str, Any]:
    raw = json.dumps(schema or {}, sort_keys=True, default=str)
    if len(raw) > MAX_SCHEMA_BYTES:
        return {"type": "object", "x-uni-note": "Schema too large to store; shown truncated."}
    return json.loads(raw)


def definition_hash(name: str, description: str, schema: dict[str, Any], annotations: dict[str, Any]) -> str:
    payload = json.dumps([name, description, schema, annotations], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode()).hexdigest()


def _leaves(exc: BaseException) -> list[BaseException]:
    if isinstance(exc, BaseExceptionGroup):
        return [leaf for e in exc.exceptions for leaf in _leaves(e)]
    out = [exc]
    seen = {id(exc)}
    cur: BaseException | None = exc.__cause__ or exc.__context__
    while cur is not None and id(cur) not in seen:
        seen.add(id(cur))
        out.append(cur)
        cur = cur.__cause__ or cur.__context__
    return out


def _from_status(code: int) -> McpFailure:
    if code in (401, 403):
        return McpFailure("auth_required", f"The server refused the request ({code}). Check the token.")
    if code == 404:
        return McpFailure("error", "The server answered 404. Check the address (it often ends in /mcp).")
    return McpFailure("error", f"The server answered with HTTP {code}.")


def explain(exc: BaseException, statuses: list[int] | None = None) -> McpFailure:
    """Put a failure into words. `statuses` are the HTTP codes seen, because the SDK reports an HTTP error
    response as a generic MCP error without its status."""
    leaves = _leaves(exc)
    for e in leaves:
        if isinstance(e, McpFailure):
            return e
        if isinstance(e, BlockedAddress):
            return McpFailure("blocked", str(e))
    errors = [c for c in statuses or [] if c >= 400]
    if errors:
        return _from_status(errors[0])
    for e in leaves:
        if isinstance(e, httpx2.HTTPStatusError):
            return _from_status(e.response.status_code)
        if isinstance(e, TimeoutError):
            return McpFailure("timeout", "The server took too long to answer.")
        if isinstance(e, httpx2.ConnectError | httpx2.ConnectTimeout):
            return McpFailure("unreachable", "Couldn't connect to the server.")
    text = " ".join(str(e) for e in leaves)
    if "401" in text or "403" in text or "Unauthorized" in text:
        return McpFailure("auth_required", "The server refused the request. Check the token.")
    name = type(leaves[0]).__name__ if leaves else "Error"
    if name in ("MCPError", "McpError"):
        return McpFailure("protocol", _clip(f"The server returned an MCP error: {leaves[0]}", 300))
    return McpFailure("error", _clip(f"The connection failed ({name}).", 300))


def _client(url: str, token: str | None, allow_private: bool, timeout: float) -> tuple[Client, httpx2.AsyncClient, list[int]]:
    headers = {"Authorization": f"Bearer {token}"} if token else None
    statuses: list[int] = []

    async def _record(response: httpx2.Response) -> None:
        statuses.append(response.status_code)

    http = httpx2.AsyncClient(
        transport=transport_factory(allow_private),
        headers=headers,
        timeout=httpx2.Timeout(timeout),
        follow_redirects=False,
        event_hooks={"response": [_record]},
    )
    client = Client(
        streamable_http_client(url, http_client=http),
        read_timeout_seconds=timeout,
        client_info=Implementation(name="uni-ai-mcp-hub", title=CLIENT_NAME, version="0.1.0"),
        cache=None,
    )
    return client, http, statuses


async def inspect(url: str, token: str | None, *, allow_private: bool, limit_seconds: float) -> tuple[Catalog, int]:
    """Connect, then list tools, resources and prompts. Returns the catalog and the time it took (ms)."""
    started = time.perf_counter()
    statuses: list[int] = []
    try:
        with anyio.fail_after(limit_seconds):
            client, http, statuses = _client(url, token, allow_private, limit_seconds)
            async with http, client:
                info = client.server_info
                caps = client.server_capabilities
                cat = Catalog(
                    server_name=_clip(info.name, 120) if info else None,
                    server_version=_clip(info.version, 40) if info else None,
                    protocol_version=client.protocol_version,
                )
                if caps.tools is not None:
                    tools = (await client.list_tools()).tools
                    cat.truncated |= len(tools) > MAX_ITEMS
                    for t in tools[:MAX_ITEMS]:
                        ann = t.annotations.model_dump(exclude_none=True, by_alias=False) if t.annotations else {}
                        desc, schema = _clip(t.description), _schema(t.input_schema)
                        cat.tools.append(
                            ToolInfo(
                                name=_clip(t.name, 160),
                                title=_clip(t.title, 160) if t.title else None,
                                description=desc,
                                input_schema=schema,
                                annotations=ann,
                                definition_hash=definition_hash(t.name, desc, schema, ann),
                            )
                        )
                if caps.resources is not None:
                    res = (await client.list_resources()).resources
                    cat.truncated |= len(res) > MAX_ITEMS
                    cat.resources = [
                        {"uri": _clip(str(r.uri), 500), "name": _clip(r.name, 160), "description": _clip(r.description, 500)}
                        for r in res[:MAX_ITEMS]
                    ]
                if caps.prompts is not None:
                    prompts = (await client.list_prompts()).prompts
                    cat.truncated |= len(prompts) > MAX_ITEMS
                    cat.prompts = [
                        {
                            "name": _clip(p.name, 160),
                            "description": _clip(p.description, 500),
                            "arguments": [_clip(a.name, 80) for a in (p.arguments or [])][:20],
                        }
                        for p in prompts[:MAX_ITEMS]
                    ]
    except Exception as exc:
        raise explain(exc, statuses) from exc
    return cat, int((time.perf_counter() - started) * 1000)


def _render(content: list[Any]) -> str:
    parts = []
    for item in content:
        kind = getattr(item, "type", "")
        if kind == "text":
            parts.append(item.text)
        elif kind in ("image", "audio"):
            parts.append(f"[{kind}: {getattr(item, 'mime_type', '')}]")
        elif kind == "resource":
            res = item.resource
            parts.append(getattr(res, "text", None) or f"[resource: {res.uri}]")
        elif kind == "resource_link":
            parts.append(f"[link: {item.uri}]")
        else:
            parts.append(f"[{kind or 'content'}]")
    return "\n".join(parts)


async def call(
    url: str, token: str | None, tool: str, arguments: dict[str, Any], *, allow_private: bool, limit_seconds: float
) -> tuple[CallOutcome, int]:
    started = time.perf_counter()
    statuses: list[int] = []
    try:
        with anyio.fail_after(limit_seconds):
            client, http, statuses = _client(url, token, allow_private, limit_seconds)
            async with http, client:
                result = await client.call_tool(tool, arguments)
                text = _render(result.content)
                if not text and result.structured_content is not None:
                    text = json.dumps(result.structured_content, ensure_ascii=False, indent=2, default=str)
    except Exception as exc:
        raise explain(exc, statuses) from exc
    truncated = len(text) > MAX_RESULT_CHARS
    return CallOutcome(is_error=bool(result.is_error), text=text[:MAX_RESULT_CHARS], truncated=truncated), int(
        (time.perf_counter() - started) * 1000
    )
