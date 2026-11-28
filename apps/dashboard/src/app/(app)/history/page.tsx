"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { getProvider } from "@uni/integrations";
import { Badge, Button, cn, EmptyState, Panel, Skeleton } from "@uni/ui";
import { ErrorNote, PageHeader } from "@/components/Shell";
import { uni, type HistoryItem, type Profile } from "@/lib/api";

const PAGE = 20;

export default function HistoryPage() {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [debounced, setDebounced] = useState("");
  const [favorites, setFavorites] = useState(false);
  const [offset, setOffset] = useState(0);
  const [open, setOpen] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebounced(q.trim());
      setOffset(0);
    }, 250);
    return () => clearTimeout(t);
  }, [q]);

  const profile = useQuery({ queryKey: ["profile"], queryFn: () => uni<Profile>("me/profile") });
  const params = new URLSearchParams({ limit: String(PAGE), offset: String(offset) });
  if (debounced) params.set("q", debounced);
  if (favorites) params.set("favorites", "true");
  const history = useQuery({
    queryKey: ["history", debounced, favorites, offset],
    queryFn: () => uni<{ items: HistoryItem[]; total: number }>(`me/history?${params}`),
  });

  const invalidate = () => qc.invalidateQueries({ queryKey: ["history"] });
  const fav = useMutation({
    mutationFn: (i: HistoryItem) => uni(`me/history/${i.id}`, { method: "PATCH", body: { favorite: !i.favorite } }),
    onSuccess: invalidate,
  });
  const del = useMutation({ mutationFn: (id: string) => uni(`me/history/${id}`, { method: "DELETE" }), onSuccess: invalidate });
  const clear = useMutation({ mutationFn: () => uni("me/history", { method: "DELETE" }), onSuccess: invalidate });

  const syncOff = profile.data && !profile.data.sync_prompt_history;

  return (
    <>
      <PageHeader
        title="Prompt history"
        description="Prompts you chose to save to your account. The extension also keeps its own history on each device."
        actions={
          history.data?.total ? (
            <Button
              variant="danger"
              size="sm"
              loading={clear.isPending}
              onClick={() => {
                if (confirm("Delete your whole account history? This can't be undone.")) clear.mutate();
              }}
            >
              Delete all
            </Button>
          ) : null
        }
      />

      {syncOff ? (
        <div className="mb-6 rounded-md border border-border p-4 text-[14px] text-fg-muted">
          History sync is off, so nothing new is saved to your account.{" "}
          <a href="/settings" className="text-accent hover:underline">
            Change this in Settings
          </a>
          .
        </div>
      ) : null}

      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <input
          className="field sm:max-w-sm"
          type="search"
          placeholder="Search prompts"
          aria-label="Search prompts"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <div className="flex rounded-md border border-border-strong p-0.5 text-[13px]" role="radiogroup" aria-label="Filter">
          {[false, true].map((f) => (
            <button
              key={String(f)}
              role="radio"
              aria-checked={favorites === f}
              onClick={() => {
                setFavorites(f);
                setOffset(0);
              }}
              className={cn("rounded-sm px-3 py-1.5", favorites === f ? "bg-surface-raised text-fg" : "text-fg-muted")}
            >
              {f ? "Favorites" : "All"}
            </button>
          ))}
        </div>
      </div>

      {history.isError ? <ErrorNote error={history.error} /> : null}
      {history.isLoading ? <Skeleton className="h-40" /> : null}

      {history.data && history.data.items.length === 0 ? (
        <EmptyState
          title={debounced || favorites ? "Nothing matches" : "No saved prompts yet"}
          body={
            debounced || favorites
              ? "Try another search or show all prompts."
              : "Turn on history sync in Settings, then tick “Save to history” in Prompt Studio or the extension."
          }
        />
      ) : null}

      <ul className="flex flex-col gap-3">
        {history.data?.items.map((i) => (
          <li key={i.id}>
            <Panel className="flex flex-col gap-3 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge>{getProvider(i.platform)?.name ?? (i.platform === "generic" ? "Studio" : i.platform)}</Badge>
                  <span className="font-mono text-[12px] text-fg-subtle">{new Date(i.created_at).toLocaleString()}</span>
                </div>
                <div className="flex items-center gap-1">
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-pressed={i.favorite}
                    aria-label={i.favorite ? "Remove from favorites" : "Add to favorites"}
                    onClick={() => fav.mutate(i)}
                    className={i.favorite ? "text-warning" : undefined}
                  >
                    {i.favorite ? "★" : "☆"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={async () => {
                      await navigator.clipboard.writeText(i.optimized);
                      setCopied(i.id);
                      setTimeout(() => setCopied(null), 1500);
                    }}
                  >
                    {copied === i.id ? "Copied" : "Copy"}
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => setOpen(open === i.id ? null : i.id)} aria-expanded={open === i.id}>
                    {open === i.id ? "Hide" : "View"}
                  </Button>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => {
                      if (confirm("Delete this prompt from your history?")) del.mutate(i.id);
                    }}
                  >
                    Delete
                  </Button>
                </div>
              </div>
              <p className={cn("text-[13px] text-fg-muted", open !== i.id && "line-clamp-2")}>{i.original}</p>
              {open === i.id ? (
                <pre className="whitespace-pre-wrap rounded-md border border-border bg-bg p-3 font-mono text-[12.5px] leading-[20px] text-fg">
                  {i.optimized}
                </pre>
              ) : null}
            </Panel>
          </li>
        ))}
      </ul>

      {history.data && history.data.total > PAGE ? (
        <div className="mt-6 flex items-center justify-between text-[13px] text-fg-muted">
          <span>
            {offset + 1}–{Math.min(offset + PAGE, history.data.total)} of {history.data.total}
          </span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
              Previous
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={offset + PAGE >= history.data.total}
              onClick={() => setOffset(offset + PAGE)}
            >
              Next
            </Button>
          </div>
        </div>
      ) : null}
    </>
  );
}
