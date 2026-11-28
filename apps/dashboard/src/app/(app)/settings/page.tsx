"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Button, Panel, PanelHeader, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { authAction, uni, type Profile } from "@/lib/api";
import { MODE_LABELS, normalizeMode, OPTIMIZATION_MODES } from "@uni/shared";

function Toggle({ label, hint, checked, onChange, disabled }: { label: string; hint: string; checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-6 border-b border-border px-5 py-4 last:border-0">
      <span className="flex flex-col gap-0.5">
        <span className="text-[14px] text-fg">{label}</span>
        <span className="text-[13px] text-fg-muted">{hint}</span>
      </span>
      <input
        type="checkbox"
        role="switch"
        className="mt-1 size-4 shrink-0 accent-[var(--uni-accent)]"
        checked={checked}
        disabled={disabled}
        onChange={(e) => onChange(e.target.checked)}
      />
    </label>
  );
}

export default function SettingsPage() {
  const qc = useQueryClient();
  const profile = useQuery({ queryKey: ["profile"], queryFn: () => uni<Profile>("me/profile") });
  const [draft, setDraft] = useState<Pick<Profile, "display_name" | "default_mode" | "custom_instructions"> | null>(null);
  const [saved, setSaved] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [deletePw, setDeletePw] = useState("");

  useEffect(() => {
    if (profile.data && !draft) {
      const { display_name, default_mode, custom_instructions } = profile.data;
      setDraft({ display_name, default_mode: normalizeMode(default_mode), custom_instructions });
    }
  }, [profile.data, draft]);

  const patch = useMutation({
    mutationFn: (body: Partial<Profile>) => uni<Profile>("me/profile", { method: "PATCH", body }),
    onSuccess: (p) => {
      qc.setQueryData(["profile"], p);
      void qc.invalidateQueries({ queryKey: ["history"] });
      void qc.invalidateQueries({ queryKey: ["usage"] });
    },
  });
  const del = useMutation({
    mutationFn: () => uni("me", { method: "DELETE", body: { password: deletePw } }),
    onSuccess: async () => {
      await authAction("logout").catch(() => undefined);
      window.location.href = "/signup";
    },
  });

  async function exportData() {
    setExporting(true);
    try {
      const data = await uni<unknown>("me/export");
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `uni-ai-export-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } finally {
      setExporting(false);
    }
  }

  const p = profile.data;

  return (
    <>
      <PageHeader title="Settings" />
      {profile.isError ? <ErrorNote error={profile.error} /> : null}
      {!p || !draft ? <Skeleton className="h-96" /> : null}

      {p && draft ? (
        <div className="flex flex-col gap-6">
          <Panel>
            <PanelHeader title="Profile and defaults" />
            <form
              className="flex flex-col gap-4 p-5"
              onSubmit={(e) => {
                e.preventDefault();
                setSaved(false);
                patch.mutate(
                  { ...draft, display_name: draft.display_name || null, custom_instructions: draft.custom_instructions || null },
                  { onSuccess: () => setSaved(true) },
                );
              }}
            >
              <label className="flex flex-col gap-1.5">
                <span className="text-[13px] font-medium">Display name</span>
                <input
                  className="field max-w-sm"
                  maxLength={120}
                  value={draft.display_name ?? ""}
                  onChange={(e) => setDraft({ ...draft, display_name: e.target.value })}
                />
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="text-[13px] font-medium">Default mode</span>
                <select
                  className="field max-w-sm"
                  value={draft.default_mode}
                  onChange={(e) => setDraft({ ...draft, default_mode: e.target.value as Profile["default_mode"] })}
                >
                  {OPTIMIZATION_MODES.map((m) => (
                    <option key={m} value={m}>
                      {MODE_LABELS[m].label} · {MODE_LABELS[m].hint}
                    </option>
                  ))}
                </select>
              </label>
              <label className="flex flex-col gap-1.5">
                <span className="text-[13px] font-medium">Custom instructions</span>
                <textarea
                  className="field min-h-[120px]"
                  maxLength={4000}
                  placeholder="Added to every optimization, e.g. “Write for a technical audience. Use British spelling.”"
                  value={draft.custom_instructions ?? ""}
                  onChange={(e) => setDraft({ ...draft, custom_instructions: e.target.value })}
                />
              </label>
              <div className="flex items-center gap-3">
                <Button type="submit" loading={patch.isPending}>
                  Save changes
                </Button>
                {saved ? <span className="text-[13px] text-success">Saved.</span> : null}
              </div>
              {patch.isError ? <ErrorNote error={patch.error} /> : null}
            </form>
          </Panel>

          <Panel>
            <PanelHeader title="Privacy" />
            <Toggle
              label="Sync prompt history"
              hint="Store prompts you choose to save in your account. Turning this off deletes the synced history."
              checked={p.sync_prompt_history}
              disabled={patch.isPending}
              onChange={(v) => {
                if (!v && !confirm("Turn off sync and delete your synced history?")) return;
                patch.mutate({ sync_prompt_history: v });
              }}
            />
            <Toggle
              label="Count my activity"
              hint="Record each optimization's platform, mode, skills and score (never the prompt text) for your Overview."
              checked={p.track_activity}
              disabled={patch.isPending}
              onChange={(v) => patch.mutate({ track_activity: v })}
            />
            <label className="flex items-center justify-between gap-6 px-5 py-4">
              <span className="flex flex-col gap-0.5">
                <span className="text-[14px] text-fg">Keep history for</span>
                <span className="text-[13px] text-fg-muted">Older saved prompts are deleted automatically. 0 keeps them until you delete them.</span>
              </span>
              <select
                className="field w-36"
                value={p.history_retention_days}
                onChange={(e) => patch.mutate({ history_retention_days: Number(e.target.value) })}
              >
                {[7, 30, 90, 365, 0].map((d) => (
                  <option key={d} value={d}>
                    {d === 0 ? "No limit" : `${d} days`}
                  </option>
                ))}
              </select>
            </label>
          </Panel>

          <Panel>
            <PanelHeader title="Your data" />
            <div className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
              <p className="text-[14px] text-fg-muted">Download everything UNI stores about you as JSON.</p>
              <Button variant="secondary" loading={exporting} onClick={exportData}>
                Export my data
              </Button>
            </div>
          </Panel>

          <Panel className="border-danger/30">
            <PanelHeader title={<span className="text-danger">Delete account</span>} />
            <form
              className="flex flex-col gap-3 p-5"
              onSubmit={(e) => {
                e.preventDefault();
                if (confirm("Permanently delete your account, history, devices and settings? This can't be undone.")) del.mutate();
              }}
            >
              <p className="text-[14px] text-fg-muted">
                Deletes your account and all its data right away, and signs out every device. It can&apos;t be undone.
              </p>
              <label className="flex flex-col gap-1.5">
                <span className="text-[13px] font-medium">Confirm with your password</span>
                <input
                  className="field max-w-sm"
                  type="password"
                  autoComplete="current-password"
                  value={deletePw}
                  onChange={(e) => setDeletePw(e.target.value)}
                  required
                />
              </label>
              <Button type="submit" variant="danger" className="self-start" loading={del.isPending} disabled={!deletePw}>
                Delete my account
              </Button>
              {del.isError ? <ErrorNote error={del.error} /> : null}
            </form>
          </Panel>
        </div>
      ) : null}
    </>
  );
}
