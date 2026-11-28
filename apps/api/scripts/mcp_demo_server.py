"""A small MCP server for trying the MCP Hub locally, built with the official SDK.

    uv run python scripts/mcp_demo_server.py            # http://127.0.0.1:8765/mcp, no token
    uv run python scripts/mcp_demo_server.py --token T  # requires "Authorization: Bearer T"

The hub only reaches it with UNI_MCP_ALLOW_PRIVATE_NETWORKS=true (development). It has no access to
anything: its tools do arithmetic, echo text and tell the time.
"""

import argparse
from datetime import UTC, datetime

import uvicorn
from mcp.server import MCPServer

srv = MCPServer("uni-demo")


@srv.tool(description="Add two whole numbers.")
def add(a: int, b: int) -> int:
    return a + b


@srv.tool(description="Return the text you send, unchanged.")
def echo(text: str) -> str:
    return text


@srv.tool(description="The current time in UTC, as ISO 8601.")
def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@srv.resource("demo://readme", description="What this demo server is.")
def readme() -> str:
    return "A demo MCP server for the UNI.AI MCP Hub."


@srv.prompt(description="Ask for a short summary of a topic.")
def summarize(topic: str) -> str:
    return f"Summarize {topic} in three sentences."


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--token", default=None, help="require this bearer token")
    args = parser.parse_args()
    app = srv.streamable_http_app(json_response=True, stateless_http=True)
    if args.token:
        inner, expected = app, f"Bearer {args.token}".encode()

        async def app(scope, receive, send):  # noqa: F811 - wraps the MCP app with a token check
            if scope["type"] == "http" and dict(scope.get("headers") or []).get(b"authorization") != expected:
                await send({"type": "http.response.start", "status": 401, "headers": [(b"content-type", b"text/plain")]})
                await send({"type": "http.response.body", "body": b"unauthorized"})
                return
            await inner(scope, receive, send)

    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
