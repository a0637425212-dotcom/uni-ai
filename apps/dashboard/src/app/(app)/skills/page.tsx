"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { SkillSummary } from "@uni/shared";
import { cn, Panel, PanelHeader, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { uni } from "@/lib/api";

type State = "default" | "pinned" | "disabled";
const STATES: { id: State; label: string }[] = [
  { id: "default", label: "Auto" },
  { id: "pinned", label: "Always" },
  { id: "disabled", label: "Never" },
];
const ORDER = ["core", "marketing", "business", "development", "creative", "research"];

export default function SkillsPage() {
  const qc = useQueryClient();
  const skills = useQuery({ queryKey: ["skills"], queryFn: () => uni<{ skills: SkillSummary[] }>("skills") });
  const prefs = useQuery({ queryKey: ["skill-prefs"], queryFn: () => uni<Record<string, State>>("me/skill-preferences") });

  const setPref = useMutation({
    mutationFn: ({ skill_id, state }: { skill_id: string; state: State }) =>
      uni("me/skill-preferences", { method: "PUT", body: { skill_id, state } }),
    onMutate: async ({ skill_id, state }) => {
      await qc.cancelQueries({ queryKey: ["skill-prefs"] });
      const prev = qc.getQueryData<Record<string, State>>(["skill-prefs"]);
      qc.setQueryData<Record<string, State>>(["skill-prefs"], (p) => {
        const next = { ...(p ?? {}) };
        if (state === "default") delete next[skill_id];
        else next[skill_id] = state;
        return next;
      });
      return { prev };
    },
    onError: (_e, _v, ctx) => ctx?.prev && qc.setQueryData(["skill-prefs"], ctx.prev),
    onSettled: () => qc.invalidateQueries({ queryKey: ["skill-prefs"] }),
  });

  const groups = new Map<string, SkillSummary[]>();
  for (const s of skills.data?.skills ?? []) groups.set(s.category, [...(groups.get(s.category) ?? []), s]);

  return (
    <>
      <PageHeader
        title="Skills"
        description="The router picks skills for each prompt on its own (Auto). Set a skill to Always to include it every time, or Never to keep it out. Applies to the extension and Prompt Studio."
      />
      {skills.isError ? <ErrorNote error={skills.error} /> : null}
      {setPref.isError ? <ErrorNote error={setPref.error} /> : null}
      {skills.isLoading ? <Skeleton className="h-64" /> : null}
      <div className="flex flex-col gap-6">
        {[...groups.entries()]
          .sort(([a], [b]) => ORDER.indexOf(a) - ORDER.indexOf(b))
          .map(([cat, items]) => (
            <Panel key={cat}>
              <PanelHeader title={<span className="capitalize">{cat}</span>} meta={<span className="font-mono text-[12px] text-fg-subtle">{items.length}</span>} />
              <ul>
                {items.map((s) => {
                  const state: State = prefs.data?.[s.id] ?? "default";
                  return (
                    <li key={s.id} className="flex flex-col gap-3 border-b border-border px-4 py-3.5 last:border-0 sm:flex-row sm:items-center sm:justify-between">
                      <div className="flex min-w-0 flex-col gap-0.5">
                        <span className="text-[14px] font-medium text-fg">
                          {s.name} <span className="font-mono text-[11px] font-normal text-fg-subtle">v{s.version}</span>
                        </span>
                        <span className="text-[13px] text-fg-muted">{s.description}</span>
                      </div>
                      <div className="flex shrink-0 rounded-md border border-border-strong p-0.5" role="radiogroup" aria-label={`${s.name} activation`}>
                        {STATES.map((o) => (
                          <button
                            key={o.id}
                            role="radio"
                            aria-checked={state === o.id}
                            disabled={!prefs.data}
                            onClick={() => state !== o.id && setPref.mutate({ skill_id: s.id, state: o.id })}
                            className={cn(
                              "rounded-sm px-3 py-1 text-[12px] font-medium transition-colors",
                              state === o.id
                                ? o.id === "disabled"
                                  ? "bg-danger/10 text-danger"
                                  : o.id === "pinned"
                                    ? "bg-accent/10 text-accent"
                                    : "bg-surface-raised text-fg"
                                : "text-fg-muted hover:text-fg",
                            )}
                          >
                            {o.label}
                          </button>
                        ))}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </Panel>
          ))}
      </div>
    </>
  );
}
