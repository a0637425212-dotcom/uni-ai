# @uni/mcp-client

**Empty on purpose.** The MCP Hub is built (see `TASKS.md`), and its client lives in the API, in
`apps/api/app/mcphub`, using the official MCP Python SDK. That keeps the security-critical parts on the server:
SSRF-safe connections, encrypted tokens, tenant isolation, timeouts and per-tool permissions. The dashboard
talks to it through `/v1/me/mcp/*`.

This package stays as the place for shared TypeScript types if the extension ever needs them.
