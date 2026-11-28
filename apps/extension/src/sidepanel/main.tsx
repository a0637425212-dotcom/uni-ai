import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import type { PlatformId } from "@uni/shared";
import { getProvider } from "@uni/integrations";
import { Badge, Button, cn, EmptyState, MonoLabel, StatusDot, Wordmark } from "@uni/ui";
import "../styles.css";
import type { AuthState, PageInfo } from "../shared/messages";
import { sendToBackground } from "../shared/messages";
import {
  API_BASE_URLS,
  clearHistory,
  getHistory,
  getSettings,
  toggleFavorite,
  updateSettings,
  type ApiTarget,
  type LocalHistoryItem,
  type Settings,
} from "../shared/storage";
import { pageInfo, sendToTab } from "../shared/tabs";
import { useAuth } from "../shared/useAuth";
import { OptimizePanel } from "../ui/OptimizePanel";
import { usePanel } from "../ui/store";

type Tab = "optimize" | "history" | "settings";

/* ------------------------------------------------------------------ */
/* Optimize: works on the active tab's prompt box, or a manual draft.  */
/* ------------------------------------------------------------------ */

function OptimizeTab() {
  const [page, setPage] = useState<PageInfo | null>(null);
  const [manual, setManual] = useState("");
  const [source, setSource] = useState<"page" | "manual">("manual");
  const reset = usePanel((s) => s.reset);

  const check = useCallback(async () => {
    const info = await pageInfo();
    setPage(info);
    setSource(info?.hasInput ? "page" : "manual");
  }, []);

  useEffect(() => {
    void check();
    // Re-check when the user switches tabs or the page navigates.
    const onActivated = () => void check();
    const onUpdated = (_id: number, change: { status?: string }) => change.status === "complete" && void check();
    chrome.tabs.onActivated.addListener(onActivated);
    chrome.tabs.onUpdated.addListener(onUpdated);
    return () => {
      chrome.tabs.onActivated.removeListener(onActivated);
      chrome.tabs.onUpdated.removeListener(onUpdated);
    };
  }, [check]);

  const fromPage = source === "page" && !!page?.hasInput;
  const platform: PlatformId = fromPage && page?.platform ? page.platform : "generic";
  const platformName = page?.platform ? (getProvider(page.platform)?.name ?? page.platform) : null;

  return (
    <div className="flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-[12px] text-fg-muted">
          <StatusDot tone={page?.hasInput ? "success" : "neutral"} />
          {page?.hasInput ? `Connected to ${platformName} prompt box` : "No supported prompt box in this tab"}
        </div>
        {page?.hasInput ? (
          <div className="flex rounded-sm border border-border p-0.5 text-[11px]">
            {(["page", "manual"] as const).map((s) => (
              <button
                key={s}
                onClick={() => {
                  setSource(s);
                  reset();
                }}
                className={cn("rounded-xs px-2 py-0.5", source === s ? "bg-surface-raised text-fg" : "text-fg-muted")}
              >
                {s === "page" ? "Page" : "Manual"}
              </button>
            ))}
          </div>
        ) : null}
      </div>

      {!fromPage ? (
        <label className="flex flex-col gap-1.5">
          <MonoLabel>Your prompt</MonoLabel>
          <textarea
            value={manual}
            onChange={(e) => setManual(e.target.value)}
            rows={6}
            maxLength={20000}
            placeholder="Paste or write a prompt to optimize…"
            className="w-full resize-y rounded-sm border border-border-strong bg-bg-subtle p-3 text-[13px] leading-relaxed text-fg outline-none placeholder:text-fg-subtle focus:border-fg-subtle"
          />
        </label>
      ) : null}

      <OptimizePanel
        key={fromPage ? `page-${platform}` : "manual"}
        platform={platform}
        readPrompt={async () =>
          fromPage ? sendToTab<string | null>({ type: "page:getPrompt" }) : manual
        }
        applyPrompt={
          fromPage ? async (text) => (await sendToTab<boolean>({ type: "page:setPrompt", text })) === true : undefined
        }
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* History: local to this browser.                                     */
/* ------------------------------------------------------------------ */

function HistoryTab() {
  const [items, setItems] = useState<LocalHistoryItem[] | null>(null);
  const [query, setQuery] = useState("");
  const [copied, setCopied] = useState<string | null>(null);

  const load = useCallback(() => void getHistory().then(setItems), []);
  useEffect(load, [load]);

  if (!items) return null;
  const q = query.trim().toLowerCase();
  const shown = q ? items.filter((i) => i.original.toLowerCase().includes(q) || i.optimized.toLowerCase().includes(q)) : items;

  if (items.length === 0) {
    return (
      <EmptyState
        title="No optimizations yet"
        body="Optimized prompts are kept here, on this device only. Turn this off in Settings."
      />
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search history"
          className="h-8 flex-1 rounded-sm border border-border-strong bg-bg-subtle px-2.5 text-[13px] text-fg outline-none placeholder:text-fg-subtle focus:border-fg-subtle"
        />
        <Button
          size="sm"
          variant="ghost"
          onClick={async () => {
            if (!confirm("Delete all local history? Favorites are deleted too.")) return;
            await clearHistory();
            load();
          }}
        >
          Clear
        </Button>
      </div>
      <MonoLabel>Stored on this device · {items.length} items</MonoLabel>
      <ul className="flex flex-col gap-2">
        {shown.map((item) => (
          <li key={item.id} className="flex flex-col gap-2 rounded-md border border-border p-3">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[11px] text-fg-subtle">
                {getProvider(item.platform)?.name ?? item.platform} · {new Date(item.createdAt).toLocaleString()}
              </span>
              <button
                aria-label={item.favorite ? "Remove from favorites" : "Add to favorites"}
                aria-pressed={item.favorite}
                onClick={async () => {
                  await toggleFavorite(item.id);
                  load();
                }}
                className={cn("text-[14px]", item.favorite ? "text-warning" : "text-fg-subtle hover:text-fg")}
              >
                {item.favorite ? "★" : "☆"}
              </button>
            </div>
            <p className="line-clamp-2 text-[12px] text-fg-muted">{item.original}</p>
            <p className="line-clamp-4 whitespace-pre-wrap text-[13px] text-fg">{item.optimized}</p>
            <div className="flex flex-wrap items-center gap-1.5">
              {item.skills.slice(0, 4).map((s) => (
                <Badge key={s}>{s}</Badge>
              ))}
              <Button
                size="sm"
                variant="secondary"
                className="ml-auto"
                onClick={async () => {
                  await navigator.clipboard.writeText(item.optimized);
                  setCopied(item.id);
                  setTimeout(() => setCopied(null), 1500);
                }}
              >
                {copied === item.id ? "Copied" : "Copy"}
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Settings: account pairing, defaults, privacy.                       */
/* ------------------------------------------------------------------ */

function Toggle({
  label,
  hint,
  checked,
  onChange,
}: {
  label: string;
  hint: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 py-2">
      <span className="flex flex-col gap-0.5">
        <span className="text-[13px] text-fg">{label}</span>
        <span className="text-[12px] text-fg-muted">{hint}</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="mt-0.5 size-4 accent-[var(--uni-accent)]"
      />
    </label>
  );
}

function AccountSection({ auth }: { auth: AuthState | null }) {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!auth) return null;

  if (auth.signedIn) {
    return (
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-[13px]">
          <StatusDot tone="success" />
          <span className="text-fg">{auth.email}</span>
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={async () => {
            setBusy(true);
            await sendToBackground({ type: "auth:logout" });
            setBusy(false);
          }}
          loading={busy}
        >
          Disconnect
        </Button>
      </div>
    );
  }

  return (
    <form
      className="flex flex-col gap-2"
      onSubmit={async (e) => {
        e.preventDefault();
        setBusy(true);
        setError(null);
        const res = await sendToBackground({ type: "auth:pair", code });
        setBusy(false);
        if (!res.ok) setError(res.error.message);
        else setCode("");
      }}
    >
      <p className="text-[13px] text-fg-muted">
        Optional. Pair to use your skill preferences and sync history. In the dashboard, open <strong>Devices</strong> and
        create a pairing code. UNI never asks for your ChatGPT or Claude password.
      </p>
      <div className="flex gap-2">
        <input
          value={code}
          onChange={(e) => setCode(e.target.value)}
          placeholder="XXXX-XXXX"
          aria-label="Pairing code"
          autoComplete="off"
          spellCheck={false}
          maxLength={9}
          className="h-10 flex-1 rounded-sm border border-border-strong bg-bg-subtle px-3 font-mono text-[14px] uppercase tracking-[0.1em] text-fg outline-none placeholder:text-fg-subtle focus:border-fg-subtle"
        />
        <Button type="submit" loading={busy} disabled={code.trim().length < 8}>
          Pair
        </Button>
      </div>
      {error ? (
        <p className="text-[12px] text-danger" role="alert">
          {error}
        </p>
      ) : null}
    </form>
  );
}

function SettingsTab({ auth }: { auth: AuthState | null }) {
  const [s, setS] = useState<Settings | null>(null);
  useEffect(() => void getSettings().then(setS), []);
  if (!s) return null;

  const set = async (patch: Partial<Settings>) => setS(await updateSettings(patch));

  return (
    <div className="flex flex-col gap-6">
      <section className="flex flex-col gap-3">
        <MonoLabel>Account</MonoLabel>
        <AccountSection auth={auth} />
      </section>

      <section className="flex flex-col divide-y divide-border">
        <MonoLabel className="pb-2">Behavior</MonoLabel>
        <Toggle
          label="Show UNI button on supported sites"
          hint="The small button next to the prompt box on ChatGPT and Claude."
          checked={s.showInlineButton}
          onChange={(v) => void set({ showInlineButton: v })}
        />
        <Toggle
          label="Allow reading the prompt box"
          hint="Only when you click Optimize. Turning this off shows the consent screen again."
          checked={s.consentReadPrompt}
          onChange={(v) => void set({ consentReadPrompt: v })}
        />
      </section>

      <section className="flex flex-col divide-y divide-border">
        <MonoLabel className="pb-2">Privacy</MonoLabel>
        <Toggle
          label="Keep local history"
          hint="Store optimizations on this device (last 50, plus favorites)."
          checked={s.keepLocalHistory}
          onChange={(v) => void set({ keepLocalHistory: v })}
        />
        <Toggle
          label="Save to account history"
          hint="Requires a paired account with history sync turned on in the dashboard."
          checked={s.saveToAccountHistory}
          onChange={(v) => void set({ saveToAccountHistory: v })}
        />
      </section>

      <section className="flex flex-col gap-2">
        <MonoLabel>API</MonoLabel>
        <select
          value={s.apiTarget}
          onChange={(e) => void set({ apiTarget: e.target.value as ApiTarget })}
          className="h-9 rounded-sm border border-border-strong bg-bg-subtle px-2 text-[13px] text-fg"
        >
          {(Object.keys(API_BASE_URLS) as ApiTarget[]).map((k) => (
            // There is no hosted UNI API yet: outside a store build it can't be picked (UNI.AI runs on this computer).
            <option key={k} value={k} disabled={k === "production" && !HOSTED_API_BUILD && s.apiTarget !== "production"}>
              {k === "local" ? "This computer" : HOSTED_API_BUILD ? "Hosted" : "Hosted (not available yet)"} · {API_BASE_URLS[k]}
            </option>
          ))}
        </select>
        <p className="text-[12px] text-fg-muted">
          The Community Preview talks to the UNI API that start.bat runs on this computer. A pairing belongs to one API.
        </p>
      </section>
    </div>
  );
}

/* ------------------------------------------------------------------ */

const HOSTED_API_BUILD = import.meta.env.VITE_UNI_API_TARGET === "production";

function SidePanel() {
  const [tab, setTab] = useState<Tab>("optimize");
  const { auth } = useAuth();

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-10 flex items-center justify-between border-b border-border bg-bg/95 px-4 py-3 backdrop-blur">
        <Wordmark size="sm" />
        <span className="flex items-center gap-1.5 font-mono text-[11px] text-fg-subtle">
          <StatusDot tone={auth?.signedIn ? "success" : "neutral"} />
          {auth?.signedIn ? "Paired" : "Guest"}
        </span>
      </header>
      <nav className="flex gap-1 border-b border-border px-3" role="tablist">
        {(["optimize", "history", "settings"] as const).map((t) => (
          <button
            key={t}
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={cn(
              "-mb-px border-b-2 px-2.5 py-2 text-[13px] capitalize transition-colors",
              tab === t ? "border-accent text-fg" : "border-transparent text-fg-muted hover:text-fg",
            )}
          >
            {t}
          </button>
        ))}
      </nav>
      <main className="flex-1 p-4">
        {tab === "optimize" ? <OptimizeTab /> : null}
        {tab === "history" ? <HistoryTab /> : null}
        {tab === "settings" ? <SettingsTab auth={auth} /> : null}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SidePanel />
  </StrictMode>,
);
