"use client";

import { type OptimizationMode, UniApiError } from "@uni/shared";

/** Calls the UNI API through this app's same-origin proxy (/api/uni/*). */
export async function uni<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const res = await fetch(`/api/uni/${path.replace(/^\//, "")}`, {
    method: init.method ?? "GET",
    headers: init.body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
    credentials: "same-origin",
  }).catch(() => {
    throw new UniApiError(0, "network_error", "Can't reach the dashboard server.");
  });
  if (res.status === 204) return undefined as T;
  const json = (await res.json().catch(() => null)) as { error?: { code: string; message: string } } | null;
  if (!res.ok) {
    if (res.status === 401 && typeof window !== "undefined") {
      window.location.href = `/login?next=${encodeURIComponent(window.location.pathname)}`;
    }
    throw new UniApiError(res.status, json?.error?.code ?? "http_error", json?.error?.message ?? `Request failed (${res.status}).`);
  }
  return json as T;
}

export async function authAction<T>(action: "login" | "signup" | "logout", body?: unknown): Promise<T> {
  const res = await fetch(`/api/auth/${action}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
    credentials: "same-origin",
  }).catch(() => {
    throw new UniApiError(0, "network_error", "Can't reach the dashboard server.");
  });
  const json = (await res.json().catch(() => null)) as { error?: { code: string; message: string } } | null;
  if (!res.ok) throw new UniApiError(res.status, json?.error?.code ?? "http_error", json?.error?.message ?? "Request failed.");
  return json as T;
}

export function errorMessage(err: unknown): string {
  if (err instanceof UniApiError) return err.message;
  return "Something went wrong.";
}

export interface Me {
  id: string;
  email: string;
  email_verified: boolean;
  plan: string;
}

export interface Profile {
  display_name: string | null;
  default_mode: OptimizationMode;
  custom_instructions: string | null;
  sync_prompt_history: boolean;
  track_activity: boolean;
  history_retention_days: number;
}

export interface Usage {
  period_days: number;
  source: "observed";
  note: string;
  optimizations: number;
  ai_optimizations: number;
  local_optimizations: number;
  by_platform: Record<string, number>;
  by_day: { date: string; count: number }[];
  top_skills: [string, number][];
  engine_tokens: Record<string, number>;
  average_quality: number | null;
  subscriptions_tracked: number;
  tracking_enabled: boolean;
}

export interface HistoryItem {
  id: string;
  platform: string;
  original: string;
  optimized: string;
  skill_ids: string[];
  favorite: boolean;
  created_at: string;
}

export interface Device {
  id: string;
  kind: string;
  name: string;
  created_at: string;
  last_seen_at: string;
  current: boolean;
}

export type SubscriptionKind = "consumer" | "api";
export type BillingCycle = "monthly" | "annual";
export type SubscriptionStatus = "active" | "trial" | "paused" | "canceled";

/** What the user types in; prices are hundredths of the currency unit (cents). */
export interface SubscriptionInput {
  provider_id: string;
  provider_name: string | null;
  kind: SubscriptionKind;
  plan: string;
  price_minor: number;
  currency: string;
  billing_cycle: BillingCycle;
  renewal_date: string | null;
  status: SubscriptionStatus;
  remind_days_before: number;
  notes: string | null;
}

export interface Subscription extends SubscriptionInput {
  id: string;
  provider_name: string;
  next_renewal: string | null;
  days_until_renewal: number | null;
  source: string;
  last_synced_at: string | null;
  created_at: string;
  monthly_minor: number;
  annual_minor: number;
}

export interface SubscriptionInsight {
  kind: "duplicate" | "underused" | "no_renewal_date";
  title: string;
  evidence: string;
  limitation: string;
  subscription_ids: string[];
}

export interface SubscriptionSummary {
  as_of: string;
  note: string;
  totals: { kind: SubscriptionKind; currency: string; monthly_minor: number; annual_minor: number; count: number }[];
  not_counted: Record<string, number>;
  renewals: { subscription_id: string; date: string; price_minor: number; currency: string }[];
  reminders_due: string[];
  insights: SubscriptionInsight[];
  activity_tracking: boolean;
}

export interface SubscriptionList {
  items: Subscription[];
  summary: SubscriptionSummary;
}

/** Format hundredths of a currency unit. Never converts between currencies. */
export function money(minor: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(minor / 100);
  } catch {
    return `${(minor / 100).toFixed(2)} ${currency}`;
  }
}

/** "2026-12-01" as a local calendar date (no time-zone shift). */
export function calendarDate(iso: string, opts: Intl.DateTimeFormatOptions = { month: "short", day: "numeric", year: "numeric" }): string {
  const [y, m, d] = parseDay(iso);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, opts);
}

/** "2026-12-01" → [2026, 12, 1]. */
export function parseDay(iso: string): [number, number, number] {
  const [y = 1970, m = 1, d = 1] = iso.split("-").map(Number);
  return [y, m, d];
}

// ── MCP Hub ────────────────────────────────────────────────────────────────
// Everything a server sends (names, descriptions, hints, output) is untrusted: render it as plain text only.

export type McpStatus = "untested" | "ok" | "auth_required" | "unreachable" | "timeout" | "blocked" | "protocol" | "error";

export interface McpTool {
  name: string;
  title: string | null;
  description: string;
  input_schema: { type?: string; properties?: Record<string, { type?: string; description?: string }>; required?: string[] };
  annotations: { read_only_hint?: boolean; destructive_hint?: boolean; idempotent_hint?: boolean; open_world_hint?: boolean; title?: string };
  enabled: boolean;
  changed: boolean;
  available: boolean;
}

export interface McpLogEntry {
  action: "test" | "call";
  tool_name: string | null;
  status: string;
  duration_ms: number | null;
  detail: string | null;
  created_at: string;
}

export interface McpServer {
  id: string;
  name: string;
  url: string;
  transport: string;
  auth_type: "none" | "bearer" | "oauth";
  has_token: boolean;
  status: McpStatus;
  last_checked_at: string | null;
  last_error: string | null;
  latency_ms: number | null;
  server_info: { name?: string | null; version?: string | null; protocol_version?: string | null; truncated?: boolean };
  tool_count: number;
  enabled_tool_count: number;
  created_at: string;
}

export interface McpServerDetail extends McpServer {
  tools: McpTool[];
  resources: { uri: string; name: string; description: string }[];
  prompts: { name: string; description: string; arguments: string[] }[];
  logs: McpLogEntry[];
  note: string;
}

export interface McpCallResult {
  is_error: boolean;
  text: string;
  truncated: boolean;
  duration_ms: number;
  note: string;
}
