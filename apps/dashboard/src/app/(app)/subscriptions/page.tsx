"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { getProvider, providers } from "@uni/integrations";
import { Badge, Button, EmptyState, MonoLabel, Panel, PanelHeader, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import {
  calendarDate,
  errorMessage,
  money,
  parseDay,
  uni,
  type Subscription,
  type SubscriptionInput,
  type SubscriptionList,
  type SubscriptionStatus,
} from "@/lib/api";

const CURRENCIES = ["USD", "EUR", "GBP", "MAD", "CAD", "CHF", "AED", "SAR", "INR", "JPY"];
const STATUS_LABEL: Record<SubscriptionStatus, string> = { active: "Active", trial: "Trial", paused: "Paused", canceled: "Cancelled" };
const STATUS_TONE = { active: "success", trial: "info", paused: "neutral", canceled: "neutral" } as const;

const EMPTY: SubscriptionInput = {
  provider_id: "chatgpt",
  provider_name: null,
  kind: "consumer",
  plan: "",
  price_minor: 0,
  currency: "USD",
  billing_cycle: "monthly",
  renewal_date: null,
  status: "active",
  remind_days_before: 7,
  notes: null,
};

function kindFor(providerId: string): SubscriptionInput["kind"] {
  return getProvider(providerId)?.kind === "api" ? "api" : "consumer";
}

/* ------------------------------------------------------------------ */
/* Form                                                                */
/* ------------------------------------------------------------------ */

function SubscriptionForm({
  initial,
  onDone,
  editingId,
}: {
  initial: SubscriptionInput;
  editingId: string | null;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState<SubscriptionInput>(initial);
  const [price, setPrice] = useState(initial.price_minor ? (initial.price_minor / 100).toFixed(2) : "");
  const set = <K extends keyof SubscriptionInput>(k: K, v: SubscriptionInput[K]) => setForm((f) => ({ ...f, [k]: v }));

  const save = useMutation({
    mutationFn: () => {
      const price_minor = Math.round(Number(price.replace(",", ".")) * 100);
      const body = { ...form, price_minor, provider_name: form.provider_id === "other" ? form.provider_name : null };
      return editingId
        ? uni<Subscription>(`me/subscriptions/${editingId}`, { method: "PATCH", body })
        : uni<Subscription>("me/subscriptions", { method: "POST", body });
    },
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["subscriptions"] });
      onDone();
    },
  });

  const priceOk = price.trim() !== "" && Number.isFinite(Number(price.replace(",", "."))) && Number(price.replace(",", ".")) >= 0;
  const valid = form.plan.trim() && priceOk && (form.provider_id !== "other" || (form.provider_name ?? "").trim());
  const provider = getProvider(form.provider_id);

  return (
    <Panel>
      <PanelHeader title={editingId ? "Edit subscription" : "Add a subscription"} meta={<Badge>Entered by you</Badge>} />
      <form
        className="grid gap-4 p-5 sm:grid-cols-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (valid) save.mutate();
        }}
      >
        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Provider
          <select
            className="field"
            value={form.provider_id}
            onChange={(e) => setForm((f) => ({ ...f, provider_id: e.target.value, kind: kindFor(e.target.value) }))}
          >
            <optgroup label="Assistants">
              {providers.filter((p) => p.kind === "chat").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </optgroup>
            <optgroup label="Media and models">
              {providers.filter((p) => p.kind === "media" || p.kind === "aggregator").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </optgroup>
            <optgroup label="API billing">
              {providers.filter((p) => p.kind === "api").map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </optgroup>
            <option value="other">Other…</option>
          </select>
        </label>

        {form.provider_id === "other" ? (
          <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
            Provider name
            <input className="field" maxLength={120} required value={form.provider_name ?? ""} onChange={(e) => set("provider_name", e.target.value)} />
          </label>
        ) : (
          <fieldset className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
            <legend className="mb-1.5">Type</legend>
            <div className="flex gap-4 text-[14px] text-fg">
              {(["consumer", "api"] as const).map((k) => (
                <label key={k} className="flex items-center gap-2">
                  <input type="radio" name="kind" className="accent-[var(--uni-accent)]" checked={form.kind === k} onChange={() => set("kind", k)} />
                  {k === "consumer" ? "Plan (app or website)" : "API billing"}
                </label>
              ))}
            </div>
          </fieldset>
        )}

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Plan
          <input className="field" maxLength={120} required placeholder="e.g. Plus, Pro, Team" value={form.plan} onChange={(e) => set("plan", e.target.value)} />
        </label>

        <div className="grid grid-cols-[1fr_7rem] gap-2">
          <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
            Price
            <input className="field" inputMode="decimal" required placeholder="20.00" value={price} onChange={(e) => setPrice(e.target.value)} />
          </label>
          <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
            Currency
            <select className="field" value={form.currency} onChange={(e) => set("currency", e.target.value)}>
              {(CURRENCIES.includes(form.currency) ? CURRENCIES : [form.currency, ...CURRENCIES]).map((c) => <option key={c}>{c}</option>)}
            </select>
          </label>
        </div>

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Billed
          <select className="field" value={form.billing_cycle} onChange={(e) => set("billing_cycle", e.target.value as SubscriptionInput["billing_cycle"])}>
            <option value="monthly">Monthly</option>
            <option value="annual">Yearly</option>
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Next renewal date
          <input className="field" type="date" value={form.renewal_date ?? ""} onChange={(e) => set("renewal_date", e.target.value || null)} />
        </label>

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Status
          <select className="field" value={form.status} onChange={(e) => set("status", e.target.value as SubscriptionStatus)}>
            {Object.entries(STATUS_LABEL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted">
          Remind me
          <select className="field" value={form.remind_days_before} onChange={(e) => set("remind_days_before", Number(e.target.value))}>
            <option value={0}>Never</option>
            {[1, 3, 7, 14, 30].map((d) => <option key={d} value={d}>{d === 1 ? "1 day before" : `${d} days before`}</option>)}
          </select>
        </label>

        <label className="flex flex-col gap-1.5 text-[13px] text-fg-muted sm:col-span-2">
          Notes
          <textarea className="field min-h-[72px]" maxLength={1000} value={form.notes ?? ""} onChange={(e) => set("notes", e.target.value || null)} />
        </label>

        <p className="text-[13px] text-fg-subtle sm:col-span-2">
          Copy the plan, price and date from{" "}
          {provider?.billingUrl ? (
            <a className="text-accent hover:underline" href={provider.billingUrl} target="_blank" rel="noreferrer">
              {provider.name}&apos;s billing page
            </a>
          ) : (
            "the provider's billing page"
          )}
          . {form.kind === "api" ? "API billing is counted apart from app plans." : "A plan here never includes API credits."}
        </p>

        {save.isError ? <p role="alert" className="text-[13px] text-danger sm:col-span-2">{errorMessage(save.error)}</p> : null}

        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" disabled={!valid} loading={save.isPending}>
            {editingId ? "Save changes" : "Add subscription"}
          </Button>
          <Button type="button" variant="ghost" onClick={onDone}>
            Cancel
          </Button>
        </div>
      </form>
    </Panel>
  );
}

/* ------------------------------------------------------------------ */
/* Page                                                                */
/* ------------------------------------------------------------------ */

function Stat({ label, value, hint }: { label: string; value: React.ReactNode; hint?: React.ReactNode }) {
  return (
    <Panel className="flex flex-col gap-2 p-5">
      <span className="text-[13px] text-fg-muted">{label}</span>
      <span className="font-display text-[34px] leading-none tracking-[-0.03em] text-fg">{value}</span>
      {hint ? <span className="text-[12px] text-fg-subtle">{hint}</span> : null}
    </Panel>
  );
}

function Calendar({ data }: { data: SubscriptionList }) {
  const byId = useMemo(() => new Map(data.items.map((s) => [s.id, s])), [data.items]);
  const months = useMemo(() => {
    const [y, m] = parseDay(data.summary.as_of);
    return Array.from({ length: 12 }, (_, i) => {
      const d = new Date(y, m - 1 + i, 1);
      const key = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
      return { key, label: d.toLocaleDateString(undefined, { month: "short", year: "2-digit" }), items: data.summary.renewals.filter((r) => r.date.startsWith(key)) };
    });
  }, [data]);

  return (
    <div className="grid grid-cols-2 gap-px overflow-hidden rounded-b-md bg-border sm:grid-cols-3 lg:grid-cols-4">
      {months.map((mo) => {
        // The month total covers app plans only; API billing is listed but never added to it.
        const sums = new Map<string, number>();
        for (const r of mo.items) {
          if (byId.get(r.subscription_id)?.kind !== "api") sums.set(r.currency, (sums.get(r.currency) ?? 0) + r.price_minor);
        }
        return (
          <div key={mo.key} className="flex min-h-[132px] flex-col gap-2 bg-bg-subtle p-3">
            <div className="flex items-baseline justify-between gap-2">
              <MonoLabel>{mo.label}</MonoLabel>
              <span className="font-mono text-[11px] text-fg-muted" title="App plans renewing this month">
                {[...sums].map(([c, v]) => money(v, c)).join(" · ")}
              </span>
            </div>
            <ul className="flex flex-col gap-1">
              {mo.items.map((r) => {
                const s = byId.get(r.subscription_id);
                return (
                  <li key={`${r.subscription_id}-${r.date}`} className="flex justify-between gap-2 text-[12px]">
                    <span className="truncate text-fg">
                      <span className="font-mono text-fg-subtle">{r.date.slice(8)}</span> {s?.provider_name} {s?.plan}
                    </span>
                    <span className="shrink-0 font-mono text-fg-subtle">
                      {s?.kind === "api" ? <span className="text-[10px] text-info">API </span> : null}
                      {money(r.price_minor, r.currency)}
                    </span>
                  </li>
                );
              })}
              {mo.items.length === 0 ? <li className="text-[12px] text-fg-subtle">No renewals</li> : null}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

function Row({ s, highlighted, onEdit }: { s: Subscription; highlighted: boolean; onEdit: () => void }) {
  const qc = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const del = useMutation({
    mutationFn: () => uni(`me/subscriptions/${s.id}`, { method: "DELETE" }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["subscriptions"] }),
  });
  const p = getProvider(s.provider_id);
  const link = p?.billingUrl ?? p?.website;

  return (
    <li className={`grid gap-3 border-b border-border px-4 py-4 last:border-0 md:grid-cols-[1.4fr_1fr_1fr_auto] md:items-center ${highlighted ? "bg-warning/5" : ""}`}>
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[14px] font-medium text-fg">{s.provider_name}</span>
          <span className="text-[14px] text-fg-muted">{s.plan}</span>
          {s.kind === "api" ? <Badge tone="info">API billing</Badge> : null}
          <Badge tone={STATUS_TONE[s.status]}>{STATUS_LABEL[s.status]}</Badge>
        </div>
        <span className="text-[12px] text-fg-subtle">
          Entered by you · not synced
          {link ? (
            <>
              {" · "}
              <a href={link} target="_blank" rel="noreferrer" className="text-fg-muted hover:text-accent hover:underline">
                {p?.billingUrl ? "Billing page" : "Website"}
              </a>
            </>
          ) : null}
        </span>
        {s.notes ? <span className="text-[12px] text-fg-muted">{s.notes}</span> : null}
      </div>
      <div className="flex flex-col gap-0.5">
        <span className="font-mono text-[14px] text-fg">
          {money(s.price_minor, s.currency)} <span className="text-fg-subtle">/ {s.billing_cycle === "annual" ? "year" : "month"}</span>
        </span>
        <span className="text-[12px] text-fg-subtle">
          {s.billing_cycle === "annual" ? `${money(s.monthly_minor, s.currency)} a month` : `${money(s.annual_minor, s.currency)} a year`}
        </span>
      </div>
      <div className="flex flex-col gap-0.5 text-[13px]">
        {s.next_renewal ? (
          <>
            <span className="text-fg">{calendarDate(s.next_renewal)}</span>
            <span className={highlighted ? "text-warning" : "text-fg-subtle"}>
              {s.days_until_renewal === 0 ? "Renews today" : `In ${s.days_until_renewal} day${s.days_until_renewal === 1 ? "" : "s"}`}
            </span>
          </>
        ) : (
          <span className="text-fg-subtle">{s.status === "canceled" ? "No renewal" : "No date entered"}</span>
        )}
      </div>
      <div className="flex gap-1">
        <Button size="sm" variant="ghost" onClick={onEdit}>
          Edit
        </Button>
        {confirming ? (
          <>
            <Button size="sm" variant="danger" loading={del.isPending} onClick={() => del.mutate()}>
              Remove
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirming(false)}>
              Keep
            </Button>
          </>
        ) : (
          <Button size="sm" variant="ghost" onClick={() => setConfirming(true)} aria-label={`Remove ${s.provider_name} ${s.plan}`}>
            Remove
          </Button>
        )}
      </div>
    </li>
  );
}

export default function SubscriptionsPage() {
  const list = useQuery({ queryKey: ["subscriptions"], queryFn: () => uni<SubscriptionList>("me/subscriptions") });
  const [editing, setEditing] = useState<{ id: string | null; initial: SubscriptionInput } | null>(null);
  const data = list.data;
  const due = new Set(data?.summary.reminders_due ?? []);
  const consumer = data?.summary.totals.filter((t) => t.kind === "consumer") ?? [];
  const api = data?.summary.totals.filter((t) => t.kind === "api") ?? [];
  const left = data ? Object.entries(data.summary.not_counted).filter(([, n]) => n > 0) : [];

  const startEdit = (s: Subscription) => {
    // Only the editable fields: the API refuses computed ones (next_renewal, totals, ...).
    const initial = Object.fromEntries(
      (Object.keys(EMPTY) as (keyof SubscriptionInput)[]).map((k) => [k, s[k]]),
    ) as unknown as SubscriptionInput;
    setEditing({ id: s.id, initial: { ...initial, provider_name: s.provider_id === "other" ? s.provider_name : null } });
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <>
      <PageHeader
        title="Subscriptions"
        description={data?.summary.note ?? "AI plans and API billing you track here."}
        actions={editing ? null : <Button onClick={() => setEditing({ id: null, initial: EMPTY })}>Add subscription</Button>}
      />
      {list.isError ? <ErrorNote error={list.error} /> : null}

      {editing ? (
        <div className="mb-6">
          <SubscriptionForm key={editing.id ?? "new"} initial={editing.initial} editingId={editing.id} onDone={() => setEditing(null)} />
        </div>
      ) : null}

      {data && due.size > 0 ? (
        <div role="status" className="mb-6 rounded-md border border-warning/30 bg-warning/5 p-4 text-[14px] text-fg">
          <strong>Renewing soon:</strong>{" "}
          {data.items
            .filter((s) => due.has(s.id))
            .map((s) => `${s.provider_name} ${s.plan} on ${calendarDate(s.next_renewal!, { month: "short", day: "numeric" })} (${money(s.price_minor, s.currency)})`)
            .join("; ")}
          .
        </div>
      ) : null}

      {!data ? (
        <div className="grid gap-4 sm:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => <Skeleton key={i} className="h-[118px]" />)}
        </div>
      ) : data.items.length === 0 && !editing ? (
        <EmptyState
          title="No subscriptions yet"
          body="Add the AI plans you pay for, such as ChatGPT Plus or Claude Pro, to see your monthly and yearly spending and upcoming renewals. Providers don't share billing with other apps, so you enter them yourself."
          action={<Button onClick={() => setEditing({ id: null, initial: EMPTY })}>Add subscription</Button>}
        />
      ) : data.items.length > 0 ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Stat
              label="App plans · per month"
              value={consumer.length ? consumer.map((t) => money(t.monthly_minor, t.currency)).join(" + ") : "—"}
              hint={consumer.length > 1 ? "Per currency, not converted" : `${consumer.reduce((n, t) => n + t.count, 0)} active`}
            />
            <Stat
              label="App plans · per year"
              value={consumer.length ? consumer.map((t) => money(t.annual_minor, t.currency)).join(" + ") : "—"}
              hint={left.length ? `Not counted: ${left.map(([k, n]) => `${n} ${STATUS_LABEL[k as SubscriptionStatus].toLowerCase()}`).join(", ")}` : "Active subscriptions only"}
            />
            <Stat
              label="API billing · per month"
              value={api.length ? api.map((t) => money(t.monthly_minor, t.currency)).join(" + ") : "—"}
              hint={api.length ? "Entered amounts, not metered usage" : "None entered"}
            />
          </div>

          {data.summary.insights.length ? (
            <Panel className="mt-6">
              <PanelHeader title="Worth a look" meta={<Badge>From your entries</Badge>} />
              <ul>
                {data.summary.insights.map((i) => (
                  <li key={`${i.kind}-${i.subscription_ids.join()}`} className="flex flex-col gap-1 border-b border-border px-4 py-3 last:border-0">
                    <span className="text-[14px] font-medium text-fg">{i.title}</span>
                    <span className="text-[13px] text-fg-muted">{i.evidence}</span>
                    <span className="text-[12px] text-fg-subtle">Limits: {i.limitation}</span>
                  </li>
                ))}
              </ul>
            </Panel>
          ) : null}

          <Panel className="mt-6">
            <PanelHeader title="Your subscriptions" meta={<span className="font-mono text-[12px] text-fg-subtle">{data.items.length}</span>} />
            <ul>
              {data.items.map((s) => (
                <Row key={s.id} s={s} highlighted={due.has(s.id)} onEdit={() => startEdit(s)} />
              ))}
            </ul>
          </Panel>

          <Panel className="mt-6">
            <PanelHeader title="Renewal calendar · next 12 months" meta={<Badge className="hidden sm:inline-flex">Projected from your dates</Badge>} />
            <Calendar data={data} />
          </Panel>

          <p className="mt-6 text-[13px] text-fg-subtle">
            UNI.AI never buys, changes or cancels a plan. To change one, use the provider&apos;s billing page.
            {data.summary.activity_tracking ? "" : " Activity tracking is off, so UNI.AI won't point out plans you seem not to use."}
          </p>
        </>
      ) : null}
    </>
  );
}
