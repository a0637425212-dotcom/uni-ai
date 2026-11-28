"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Badge, Button, cn, EmptyState, MonoLabel, Panel, PanelHeader, Skeleton, StatusDot } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { uni, type McpCallResult, type McpServer, type McpServerDetail, type McpStatus, type McpTool } from "@/lib/api";

// Everything shown from a server (names, descriptions, hints, output) is rendered as plain text, never as HTML
// or links, and never fed to the UNI Engine.

const STATUS: Record<McpStatus, { label: string; tone: "neutral" | "success" | "warning" | "danger" }> = {
  untested: { label: "Not tested", tone: "neutral" },
  ok: { label: "Connected", tone: "success" },
  auth_required: { label: "Token refused", tone: "warning" },
  timeout: { label: "Timed out", tone: "warning" },
  unreachable: { label: "Unreachable", tone: "danger" },
  blocked: { label: "Blocked address", tone: "danger" },
  protocol: { label: "MCP error", tone: "danger" },
  error: { label: "Failed", tone: "danger" },
};

const LOG_TONE: Record<string, "neutral" | "success" | "warning" | "danger"> = {
  ok: "success",
  tool_error: "warning",
  denied: "warning",
  timeout: "warning",
  auth_required: "warning",
};

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "never";
}

function host(url: string): string {
  try {
    return new URL(url).host;
  } catch {
    return url;
  }
}

function skeletonArgs(tool: McpTool | undefined): string {
  const props = tool?.input_schema.properties ?? {};
  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(props)) {
    out[k] = v.type === "integer" || v.type === "number" ? 0 : v.type === "boolean" ? false : v.type === "array" ? [] : v.type === "object" ? {} : "";
  }
  return JSON.stringify(out, null, 2);
}

// ── add a server ─────────────────────────────────────────────────────────────

function AddServer({ onDone }: { onDone: (s: McpServerDetail) => void }) {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [url, setUrl] = useState("");
  const [token, setToken] = useState("");
  const add = useMutation({
    mutationFn: () => uni<McpServerDetail>("me/mcp/servers", { method: "POST", body: { name, url, token: token || null } }),
    onSuccess: (s) => {
      void qc.invalidateQueries({ queryKey: ["mcp"] });
      onDone(s);
    },
  });
  return (
    <Panel className="mb-6">
      <PanelHeader title="Add a remote MCP server" meta={<Badge>Streamable HTTP</Badge>} />
      <form
        className="grid gap-4 p-5 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim() && url.trim()) add.mutate();
        }}
      >
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Name
          <input className="field" maxLength={120} required placeholder="e.g. Docs search" value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Server address
          <input
            className="field font-mono text-[13px]"
            type="url"
            inputMode="url"
            required
            spellCheck={false}
            placeholder="https://mcp.example.com/mcp"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted sm:col-span-2">
          Bearer token (optional)
          <input
            className="field font-mono text-[13px]"
            type="password"
            autoComplete="off"
            spellCheck={false}
            maxLength={4096}
            placeholder="Only if the server asks for one"
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
          <span className="text-[12px] text-fg-subtle">
            Use a token the server's owner issued for this. It's stored encrypted and never shown again. Never paste a password or a browser cookie.
          </span>
        </label>
        {add.isError ? (
          <div className="sm:col-span-2">
            <ErrorNote error={add.error} />
          </div>
        ) : null}
        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" loading={add.isPending} disabled={!name.trim() || !url.trim()}>
            Add server
          </Button>
        </div>
      </form>
    </Panel>
  );
}

// ── one tool ─────────────────────────────────────────────────────────────────

function Hints({ a }: { a: McpTool["annotations"] }) {
  const hints: { label: string; tone: "neutral" | "warning" | "danger" }[] = [];
  if (a.read_only_hint) hints.push({ label: "Read-only", tone: "neutral" });
  if (a.destructive_hint) hints.push({ label: "Can change or delete", tone: "danger" });
  else if (a.read_only_hint === false) hints.push({ label: "Can change things", tone: "warning" });
  if (a.open_world_hint) hints.push({ label: "Reaches outside services", tone: "warning" });
  if (!hints.length) return null;
  return (
    <span className="flex flex-wrap gap-1.5" title="Hints the server gives about this tool. UNI.AI can't verify them.">
      {hints.map((h) => (
        <Badge key={h.label} tone={h.tone}>
          {h.label}
        </Badge>
      ))}
    </span>
  );
}

function ToolRow({ tool, busy, onToggle }: { tool: McpTool; busy: boolean; onToggle: (enabled: boolean) => void }) {
  const [open, setOpen] = useState(false);
  const params = Object.entries(tool.input_schema.properties ?? {});
  const required = new Set(tool.input_schema.required ?? []);
  return (
    <li className={cn("border-b border-border px-4 py-3.5 last:border-0", !tool.available && "opacity-60")}>
      <div className="flex items-start justify-between gap-4">
        <div className="flex min-w-0 flex-col gap-1.5">
          <span className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[13px] text-fg">{tool.name}</span>
            {tool.title && tool.title !== tool.name ? <span className="text-[13px] text-fg-muted">{tool.title}</span> : null}
            {!tool.available ? <Badge>No longer offered</Badge> : null}
            {tool.changed ? <Badge tone="warning">Changed since you allowed it</Badge> : null}
          </span>
          {tool.description ? <p className="whitespace-pre-wrap break-words text-[13px] text-fg-muted">{tool.description}</p> : null}
          <Hints a={tool.annotations} />
          {params.length ? (
            <button type="button" className="self-start text-[12px] text-fg-subtle underline-offset-2 hover:text-fg hover:underline" onClick={() => setOpen(!open)}>
              {open ? "Hide" : "Show"} {params.length} parameter{params.length === 1 ? "" : "s"}
            </button>
          ) : null}
          {open ? (
            <ul className="flex flex-col gap-1 rounded-md border border-border bg-surface/40 p-3">
              {params.map(([k, v]) => (
                <li key={k} className="text-[12px]">
                  <span className="font-mono text-fg">{k}</span>
                  <span className="font-mono text-fg-subtle"> {v.type ?? "any"}</span>
                  {required.has(k) ? <span className="text-fg-subtle"> · required</span> : null}
                  {v.description ? <span className="text-fg-muted"> · {v.description}</span> : null}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
        <button
          type="button"
          role="switch"
          aria-checked={tool.enabled}
          aria-label={`Allow ${tool.name}`}
          disabled={busy || (!tool.available && !tool.enabled)}
          onClick={() => onToggle(!tool.enabled)}
          className={cn(
            "relative mt-0.5 inline-flex h-6 w-11 shrink-0 items-center rounded-full border transition-colors disabled:cursor-not-allowed disabled:opacity-50",
            tool.enabled ? "border-accent bg-accent" : "border-border-strong bg-surface",
          )}
        >
          <span className={cn("inline-block size-4 rounded-full bg-fg transition-transform", tool.enabled ? "translate-x-6 bg-black" : "translate-x-1")} />
        </button>
      </div>
    </li>
  );
}

// ── run a tool ───────────────────────────────────────────────────────────────

function RunTool({ server }: { server: McpServerDetail }) {
  const qc = useQueryClient();
  const allowed = server.tools.filter((t) => t.enabled && t.available);
  const [name, setName] = useState(allowed[0]?.name ?? "");
  const tool = allowed.find((t) => t.name === name) ?? allowed[0];
  const [args, setArgs] = useState(() => skeletonArgs(tool));
  const [parseError, setParseError] = useState<string | null>(null);
  useEffect(() => {
    if (!allowed.some((t) => t.name === name)) setName(allowed[0]?.name ?? "");
  }, [allowed, name]);

  const run = useMutation({
    mutationFn: (body: { tool: string; arguments: Record<string, unknown> }) =>
      uni<McpCallResult>(`me/mcp/servers/${server.id}/call`, { method: "POST", body }),
    onSettled: () => void qc.invalidateQueries({ queryKey: ["mcp", server.id] }),
  });

  if (!allowed.length) {
    return (
      <Panel className="mb-6">
        <PanelHeader title="Run a tool" />
        <p className="p-5 text-[13px] text-fg-muted">Allow a tool above to run it here. Tools only run when you click Run.</p>
      </Panel>
    );
  }

  return (
    <Panel className="mb-6">
      <PanelHeader title="Run a tool" meta={<span className="text-[12px] text-fg-subtle">Runs once, when you click Run</span>} />
      <form
        className="flex flex-col gap-4 p-5"
        onSubmit={(e) => {
          e.preventDefault();
          if (!tool) return;
          let parsed: unknown;
          try {
            parsed = args.trim() ? JSON.parse(args) : {};
          } catch {
            setParseError("The arguments aren't valid JSON.");
            return;
          }
          if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
            setParseError("The arguments must be a JSON object, like {\"query\": \"…\"}.");
            return;
          }
          setParseError(null);
          run.mutate({ tool: tool.name, arguments: parsed as Record<string, unknown> });
        }}
      >
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Tool
          <select
            className="field font-mono text-[13px]"
            value={tool?.name}
            onChange={(e) => {
              setName(e.target.value);
              setArgs(skeletonArgs(allowed.find((t) => t.name === e.target.value)));
              run.reset();
            }}
          >
            {allowed.map((t) => (
              <option key={t.name} value={t.name}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Arguments (JSON)
          <textarea className="field font-mono text-[13px]" rows={5} spellCheck={false} value={args} onChange={(e) => setArgs(e.target.value)} />
        </label>
        {parseError ? <ErrorNote error={new Error(parseError)} /> : null}
        {run.isError ? <ErrorNote error={run.error} /> : null}
        <Button type="submit" className="self-start" loading={run.isPending}>
          Run {tool?.name}
        </Button>
        {run.data ? (
          <div className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={run.data.is_error ? "warning" : "success"}>{run.data.is_error ? "Tool reported an error" : "Done"}</Badge>
              <span className="font-mono text-[12px] text-fg-subtle">{run.data.duration_ms} ms</span>
              {run.data.truncated ? <Badge>Output cut at 20,000 characters</Badge> : null}
            </div>
            <p className="text-[12px] text-fg-subtle">{run.data.note}</p>
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-md border border-border bg-surface/40 p-3 font-mono text-[12px] text-fg">
              {run.data.text || "(no output)"}
            </pre>
          </div>
        ) : null}
      </form>
    </Panel>
  );
}

// ── a server's page ──────────────────────────────────────────────────────────

function ServerDetail({ id, onRemoved }: { id: string; onRemoved: () => void }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["mcp", id], queryFn: () => uni<McpServerDetail>(`me/mcp/servers/${id}`) });
  const [token, setToken] = useState("");
  const [showToken, setShowToken] = useState(false);

  const put = (s: McpServerDetail) => {
    qc.setQueryData(["mcp", id], s);
    void qc.invalidateQueries({ queryKey: ["mcp", "list"] });
  };
  const test = useMutation({ mutationFn: () => uni<McpServerDetail>(`me/mcp/servers/${id}/test`, { method: "POST" }), onSuccess: put });
  const toggle = useMutation({
    mutationFn: (b: { tool: string; enabled: boolean }) => uni<McpServerDetail>(`me/mcp/servers/${id}/tools`, { method: "PATCH", body: b }),
    onSuccess: put,
  });
  const saveToken = useMutation({
    mutationFn: (t: string) => uni<McpServerDetail>(`me/mcp/servers/${id}`, { method: "PATCH", body: { token: t } }),
    onSuccess: (s) => {
      put(s);
      setToken("");
      setShowToken(false);
    },
  });
  const remove = useMutation({
    mutationFn: () => uni(`me/mcp/servers/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      qc.removeQueries({ queryKey: ["mcp", id] });
      void qc.invalidateQueries({ queryKey: ["mcp", "list"] });
      onRemoved();
    },
  });

  if (q.isLoading) return <Skeleton className="h-64" />;
  if (q.isError) return <ErrorNote error={q.error} />;
  const s = q.data;
  if (!s) return null;
  const st = STATUS[s.status] ?? STATUS.error;
  const tools = [...s.tools].sort((a, b) => Number(b.available) - Number(a.available) || a.name.localeCompare(b.name));

  return (
    <div className="min-w-0">
      <Panel className="mb-6">
        <PanelHeader
          title={s.name}
          meta={
            <span className="flex items-center gap-2">
              <StatusDot tone={st.tone} />
              <span className="text-[13px] text-fg-muted">{st.label}</span>
            </span>
          }
        />
        <div className="flex flex-col gap-4 p-5">
          <dl className="grid gap-x-6 gap-y-3 text-[13px] sm:grid-cols-2">
            <div className="flex flex-col gap-0.5">
              <dt className="text-fg-subtle">Address</dt>
              <dd className="break-all font-mono text-[12px] text-fg">{s.url}</dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-fg-subtle">Last checked</dt>
              <dd className="text-fg">
                {when(s.last_checked_at)}
                {s.latency_ms != null ? <span className="font-mono text-[12px] text-fg-subtle"> · {s.latency_ms} ms</span> : null}
              </dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-fg-subtle">Server says it is</dt>
              <dd className="text-fg">
                {s.server_info.name ? (
                  <>
                    <span className="font-mono text-[12px]">{s.server_info.name}</span>
                    {s.server_info.version ? <span className="font-mono text-[12px] text-fg-subtle"> {s.server_info.version}</span> : null}
                  </>
                ) : (
                  <span className="text-fg-subtle">Test the connection to find out</span>
                )}
              </dd>
            </div>
            <div className="flex flex-col gap-0.5">
              <dt className="text-fg-subtle">Protocol · sign-in</dt>
              <dd className="text-fg">
                <span className="font-mono text-[12px]">{s.server_info.protocol_version ?? "—"}</span>
                <span className="text-fg-subtle"> · {s.has_token ? "bearer token (encrypted)" : "no token"}</span>
              </dd>
            </div>
          </dl>
          {s.last_error ? (
            <p role="status" className="rounded-md border border-warning/30 bg-warning/5 p-3 text-[13px] text-fg">
              {s.last_error}
            </p>
          ) : null}
          {test.isError ? <ErrorNote error={test.error} /> : null}
          <div className="flex flex-wrap gap-2">
            <Button loading={test.isPending} onClick={() => test.mutate()} variant={s.status === "ok" ? "secondary" : "primary"}>
              {s.status === "untested" ? "Test connection" : "Test again"}
            </Button>
            <Button variant="secondary" onClick={() => setShowToken(!showToken)}>
              {s.has_token ? "Replace token" : "Add a token"}
            </Button>
          </div>
          {showToken ? (
            <form
              className="flex flex-col gap-2 rounded-md border border-border p-4"
              onSubmit={(e) => {
                e.preventDefault();
                if (token.trim()) saveToken.mutate(token);
              }}
            >
              <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
                New bearer token
                <input
                  className="field font-mono text-[13px]"
                  type="password"
                  autoComplete="off"
                  spellCheck={false}
                  maxLength={4096}
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                />
              </label>
              {saveToken.isError ? <ErrorNote error={saveToken.error} /> : null}
              <div className="flex flex-wrap gap-2">
                <Button type="submit" size="sm" loading={saveToken.isPending && !!token} disabled={!token.trim()}>
                  Save token
                </Button>
                {s.has_token ? (
                  <Button type="button" size="sm" variant="secondary" loading={saveToken.isPending && !token} onClick={() => saveToken.mutate("")}>
                    Remove token
                  </Button>
                ) : null}
              </div>
            </form>
          ) : null}
        </div>
      </Panel>

      <Panel className="mb-6">
        <PanelHeader
          title="Tools"
          meta={<span className="font-mono text-[12px] text-fg-subtle">{s.tool_count ? `${s.enabled_tool_count} of ${s.tool_count} allowed` : ""}</span>}
        />
        {tools.length ? (
          <>
            <p className="border-b border-border px-4 py-3 text-[12px] text-fg-subtle">
              {s.note} New tools start off. If a tool's description or inputs change, it's turned off until you allow it again.
            </p>
            {toggle.isError ? (
              <div className="p-4">
                <ErrorNote error={toggle.error} />
              </div>
            ) : null}
            <ul>
              {tools.map((t) => (
                <ToolRow
                  key={t.name}
                  tool={t}
                  busy={toggle.isPending && toggle.variables?.tool === t.name}
                  onToggle={(enabled) => toggle.mutate({ tool: t.name, enabled })}
                />
              ))}
            </ul>
          </>
        ) : (
          <p className="p-5 text-[13px] text-fg-muted">
            {s.status === "ok" ? "This server doesn't offer any tools." : "Test the connection to see what this server offers."}
          </p>
        )}
      </Panel>

      <RunTool key={`${s.id}:${s.tools.filter((t) => t.enabled).map((t) => t.name).join(",")}`} server={s} />

      {s.resources.length || s.prompts.length ? (
        <Panel className="mb-6">
          <PanelHeader title="Resources and prompts" meta={<span className="text-[12px] text-fg-subtle">Listed only. UNI.AI doesn't read or use them yet.</span>} />
          <ul>
            {s.resources.map((r) => (
              <li key={`r:${r.uri}`} className="flex flex-col gap-0.5 border-b border-border px-4 py-3 last:border-0">
                <span className="flex items-center gap-2">
                  <Badge>Resource</Badge>
                  <span className="text-[13px] text-fg">{r.name}</span>
                </span>
                <span className="break-all font-mono text-[12px] text-fg-subtle">{r.uri}</span>
                {r.description ? <span className="text-[12px] text-fg-muted">{r.description}</span> : null}
              </li>
            ))}
            {s.prompts.map((p) => (
              <li key={`p:${p.name}`} className="flex flex-col gap-0.5 border-b border-border px-4 py-3 last:border-0">
                <span className="flex items-center gap-2">
                  <Badge>Prompt</Badge>
                  <span className="font-mono text-[13px] text-fg">{p.name}</span>
                  {p.arguments.length ? <span className="font-mono text-[12px] text-fg-subtle">({p.arguments.join(", ")})</span> : null}
                </span>
                {p.description ? <span className="text-[12px] text-fg-muted">{p.description}</span> : null}
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}

      <Panel className="mb-6">
        <PanelHeader title="Activity" meta={<span className="text-[12px] text-fg-subtle">Last 50 · arguments and output aren't kept</span>} />
        {s.logs.length ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="text-[12px] text-fg-subtle">
                <tr className="border-b border-border">
                  <th className="px-4 py-2 font-normal">When</th>
                  <th className="px-4 py-2 font-normal">What</th>
                  <th className="px-4 py-2 font-normal">Result</th>
                  <th className="px-4 py-2 text-right font-normal">Time</th>
                </tr>
              </thead>
              <tbody>
                {s.logs.map((l, i) => (
                  <tr key={`${l.created_at}:${i}`} className="border-b border-border last:border-0 align-top">
                    <td className="whitespace-nowrap px-4 py-2.5 text-fg-muted">{when(l.created_at)}</td>
                    <td className="px-4 py-2.5 text-fg">
                      {l.action === "test" ? "Connection test" : <span className="font-mono text-[12px]">{l.tool_name}</span>}
                    </td>
                    <td className="px-4 py-2.5">
                      <span className="flex flex-col gap-1">
                        <Badge tone={LOG_TONE[l.status] ?? "danger"} className="self-start">
                          {l.status.replace("_", " ")}
                        </Badge>
                        {l.detail ? <span className="text-[12px] text-fg-subtle">{l.detail}</span> : null}
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-right font-mono text-[12px] text-fg-subtle">
                      {l.duration_ms != null ? `${l.duration_ms} ms` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="p-5 text-[13px] text-fg-muted">Nothing yet.</p>
        )}
      </Panel>

      <Panel>
        <PanelHeader title="Remove this server" />
        <div className="flex flex-col gap-3 p-5">
          <p className="text-[13px] text-fg-muted">
            Deletes the saved token, your tool choices and this activity log. To fully revoke access, also revoke the token on the server's side.
          </p>
          {remove.isError ? <ErrorNote error={remove.error} /> : null}
          <Button
            className="self-start"
            variant="danger"
            loading={remove.isPending}
            onClick={() => {
              if (confirm(`Remove “${s.name}”? Its token, tool choices and activity log are deleted.`)) remove.mutate();
            }}
          >
            Remove server
          </Button>
        </div>
      </Panel>
    </div>
  );
}

// ── page ─────────────────────────────────────────────────────────────────────

export default function McpHubPage() {
  const list = useQuery({ queryKey: ["mcp", "list"], queryFn: () => uni<McpServer[]>("me/mcp/servers") });
  const [selected, setSelected] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const servers = useMemo(() => list.data ?? [], [list.data]);
  const current = selected && servers.some((s) => s.id === selected) ? selected : (servers[0]?.id ?? null);

  return (
    <>
      <PageHeader
        title="MCP Hub"
        description="Connect remote MCP servers, see what they offer, and choose which tools may run. Every tool starts off, and a tool only runs when you click Run. UNI.AI connects to public https addresses only."
        actions={
          <Button variant={adding ? "secondary" : "primary"} onClick={() => setAdding(!adding)}>
            {adding ? "Close" : "Add server"}
          </Button>
        }
      />

      {adding || (list.isSuccess && servers.length === 0) ? (
        <AddServer
          onDone={(s) => {
            setAdding(false);
            setSelected(s.id);
          }}
        />
      ) : null}

      {list.isError ? <ErrorNote error={list.error} /> : null}
      {list.isLoading ? <Skeleton className="h-40" /> : null}

      {list.isSuccess && servers.length === 0 ? (
        <Panel>
          <EmptyState
            title="No servers yet"
            body="Add the address of a remote MCP server that speaks Streamable HTTP. Local servers (stdio) need a desktop companion app, which isn't available yet."
          />
        </Panel>
      ) : null}

      {servers.length ? (
        <div className="grid gap-6 lg:grid-cols-[16rem_minmax(0,1fr)]">
          <nav aria-label="Servers" className="flex flex-col gap-1 self-start">
            <MonoLabel className="mb-1 px-2">Servers · {servers.length}</MonoLabel>
            {servers.map((s) => {
              const st = STATUS[s.status] ?? STATUS.error;
              return (
                <button
                  key={s.id}
                  type="button"
                  aria-current={s.id === current ? "true" : undefined}
                  onClick={() => setSelected(s.id)}
                  className={cn(
                    "flex flex-col gap-1 rounded-md border px-3 py-2.5 text-left transition-colors",
                    s.id === current ? "border-border-strong bg-surface" : "border-transparent hover:bg-surface/60",
                  )}
                >
                  <span className="flex items-center gap-2 text-[14px] text-fg">
                    <StatusDot tone={st.tone} />
                    <span className="truncate">{s.name}</span>
                  </span>
                  <span className="truncate font-mono text-[11px] text-fg-subtle">{host(s.url)}</span>
                  <span className="text-[12px] text-fg-muted">
                    {st.label}
                    {s.tool_count ? ` · ${s.enabled_tool_count}/${s.tool_count} tools` : ""}
                  </span>
                </button>
              );
            })}
          </nav>
          {current ? <ServerDetail key={current} id={current} onRemoved={() => setSelected(null)} /> : null}
        </div>
      ) : null}
    </>
  );
}
