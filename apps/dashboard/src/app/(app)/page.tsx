"use client";

import { useQuery } from "@tanstack/react-query";
import type { SkillSummary } from "@uni/shared";
import { useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getProvider } from "@uni/integrations";
import { Badge, Button, EmptyState, Panel, PanelHeader, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader, useMe } from "@/components/Shell";
import { calendarDate, errorMessage, money, uni, type SubscriptionList, type Usage } from "@/lib/api";
import { IS_LOCAL } from "@/lib/local";

function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <Panel className="flex flex-col gap-2 p-5">
      <span className="text-[13px] text-fg-muted">{label}</span>
      <span className="font-display text-[40px] leading-none tracking-[-0.03em] text-fg">{value}</span>
      {hint ? <span className="text-[12px] text-fg-subtle">{hint}</span> : null}
    </Panel>
  );
}

function VerifyBanner() {
  const me = useMe();
  const [state, setState] = useState<string | null>(null);
  // A local install sends no email, so there is nothing to confirm (password reset runs on this computer).
  if (IS_LOCAL || !me.data || me.data.email_verified) return null;
  return (
    <div className="mb-6 flex flex-col gap-3 rounded-md border border-warning/30 bg-warning/5 p-4 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-[14px] text-fg">
        Confirm <strong>{me.data.email}</strong> to keep access to password reset.{" "}
        <span className="text-fg-muted">{state}</span>
      </p>
      <Button
        size="sm"
        variant="secondary"
        onClick={async () => {
          try {
            const r = await uni<{ message: string }>("auth/resend-verification", { method: "POST", body: {} });
            setState(r.message);
          } catch (err) {
            setState(errorMessage(err));
          }
        }}
      >
        Resend email
      </Button>
    </div>
  );
}

function SubscriptionsSummary() {
  const subs = useQuery({ queryKey: ["subscriptions"], queryFn: () => uni<SubscriptionList>("me/subscriptions") });
  const d = subs.data;
  if (subs.isError) return null;
  if (!d) return <Skeleton className="mt-6 h-[120px]" />;
  if (d.items.length === 0) {
    return (
      <div className="mt-6">
        <EmptyState
          title="No subscriptions tracked"
          body="Add the AI plans you pay for to see monthly and yearly spending and upcoming renewals. Providers don't share billing data, so you enter them yourself; UNI.AI never estimates your plan limits."
          action={
            <a href="/subscriptions">
              <Button variant="secondary">Add a subscription</Button>
            </a>
          }
        />
      </div>
    );
  }
  const consumer = d.summary.totals.filter((t) => t.kind === "consumer");
  const next = d.items.filter((s) => s.next_renewal && s.status !== "paused").sort((a, b) => (a.next_renewal! < b.next_renewal! ? -1 : 1))[0];
  return (
    <Panel className="mt-6">
      <PanelHeader title="Subscriptions" meta={<Badge>Entered by you</Badge>} />
      <div className="grid gap-4 p-5 sm:grid-cols-3">
        <div className="flex flex-col gap-1">
          <span className="text-[13px] text-fg-muted">App plans per month</span>
          <span className="font-mono text-[18px] text-fg">{consumer.length ? consumer.map((t) => money(t.monthly_minor, t.currency)).join(" + ") : "—"}</span>
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-[13px] text-fg-muted">Per year</span>
          <span className="font-mono text-[18px] text-fg">{consumer.length ? consumer.map((t) => money(t.annual_minor, t.currency)).join(" + ") : "—"}</span>
        </div>
        <div className="flex flex-col gap-1">
          <span className="text-[13px] text-fg-muted">Next renewal</span>
          <span className="text-[15px] text-fg">
            {next ? `${next.provider_name} ${next.plan} · ${calendarDate(next.next_renewal!, { month: "short", day: "numeric" })}` : "No dates entered"}
          </span>
        </div>
      </div>
      <div className="border-t border-border px-5 py-3 text-[13px]">
        <a href="/subscriptions" className="text-accent hover:underline">
          Manage subscriptions
        </a>
        {d.summary.insights.length ? <span className="text-fg-muted"> · {d.summary.insights.length} worth a look</span> : null}
      </div>
    </Panel>
  );
}

export default function OverviewPage() {
  const usage = useQuery({ queryKey: ["usage"], queryFn: () => uni<Usage>("me/usage") });
  const u = usage.data;
  const skills = useQuery({ queryKey: ["skills"], queryFn: () => uni<{ skills: SkillSummary[] }>("skills") });
  const skillName = (id: string) => skills.data?.skills.find((s) => s.id === id)?.name ?? id;

  return (
    <>
      <VerifyBanner />
      <PageHeader
        title="Overview"
        description={u?.note ?? "Optimizations made through UNI.AI while signed in."}
        actions={
          <a href="/studio">
            <Button>Open Prompt Studio</Button>
          </a>
        }
      />

      {usage.isError ? <ErrorNote error={usage.error} /> : null}

      {u && !u.tracking_enabled ? (
        <div className="mb-6 rounded-md border border-border p-4 text-[14px] text-fg-muted">
          Activity tracking is off, so new optimizations aren&apos;t counted.{" "}
          <a href="/settings" className="text-accent hover:underline">
            Turn it on in Settings
          </a>
          .
        </div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {u ? (
          <>
            <Stat label={`Optimizations · ${u.period_days} days`} value={u.optimizations} hint="Observed by UNI" />
            <Stat label="With the AI engine" value={u.ai_optimizations} hint={`${u.local_optimizations} used the local engine`} />
            <Stat
              label="Average quality score"
              value={u.average_quality ?? "—"}
              hint={u.average_quality === null ? "No scored optimizations yet" : "Internal score out of 10"}
            />
            <Stat
              label="Engine tokens"
              value={(u.engine_tokens.input ?? 0) + (u.engine_tokens.output ?? 0) || "—"}
              hint="UNI's own AI calls, not your plan"
            />
          </>
        ) : (
          Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-[118px]" />)
        )}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Panel className="lg:col-span-2">
          <PanelHeader title="Optimizations per day" meta={<Badge>Observed</Badge>} />
          <div className="h-[260px] p-4">
            {u && u.by_day.some((d) => d.count > 0) ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={u.by_day} margin={{ top: 8, right: 8, bottom: 0, left: -24 }}>
                  <XAxis
                    dataKey="date"
                    tickFormatter={(d: string) => d.slice(5)}
                    stroke="var(--uni-fg-subtle)"
                    fontSize={11}
                    tickLine={false}
                    axisLine={false}
                    minTickGap={24}
                  />
                  <YAxis allowDecimals={false} stroke="var(--uni-fg-subtle)" fontSize={11} tickLine={false} axisLine={false} />
                  <Tooltip
                    cursor={{ fill: "var(--uni-surface)" }}
                    contentStyle={{
                      background: "var(--uni-surface-raised)",
                      border: "1px solid var(--uni-border-strong)",
                      borderRadius: 8,
                      fontSize: 12,
                      color: "var(--uni-fg)",
                    }}
                    labelStyle={{ color: "var(--uni-fg-muted)" }}
                  />
                  <Bar dataKey="count" name="Optimizations" fill="var(--uni-accent)" radius={[3, 3, 0, 0]} maxBarSize={18} />
                </BarChart>
              </ResponsiveContainer>
            ) : u ? (
              <div className="flex h-full items-center justify-center text-center text-[14px] text-fg-muted">
                No optimizations in this period yet. Use the extension or Prompt Studio while signed in.
              </div>
            ) : (
              <Skeleton className="h-full" />
            )}
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="By platform" />
          <ul className="flex flex-col p-4">
            {u && Object.keys(u.by_platform).length ? (
              Object.entries(u.by_platform)
                .sort((a, b) => b[1] - a[1])
                .map(([id, n]) => (
                  <li key={id} className="flex items-center justify-between border-b border-border py-2.5 text-[14px] last:border-0">
                    <span className="text-fg">{getProvider(id)?.name ?? (id === "generic" ? "Prompt Studio / other" : id)}</span>
                    <span className="font-mono text-fg-muted">{n}</span>
                  </li>
                ))
            ) : (
              <li className="text-[14px] text-fg-muted">{u ? "Nothing yet." : "…"}</li>
            )}
          </ul>
          <PanelHeader title="Most used skills" className="border-t" />
          <ul className="flex flex-col p-4">
            {u && u.top_skills.length ? (
              u.top_skills.map(([id, n]) => (
                <li key={id} className="flex items-center justify-between gap-3 py-1.5 text-[13px]">
                  <span className="text-fg-muted">{skillName(id)}</span>
                  <span className="font-mono text-fg">{n}</span>
                </li>
              ))
            ) : (
              <li className="text-[14px] text-fg-muted">{u ? "Nothing yet." : "…"}</li>
            )}
          </ul>
        </Panel>
      </div>

      <SubscriptionsSummary />
    </>
  );
}
